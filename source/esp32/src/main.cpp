// Daredevil bracelet firmware: receive motor commands from the Jetson over
// Wi-Fi (UDP) or USB serial, drive the vibration motors with PWM, and fail safe
// (motors off) if the link goes quiet. Event patterns (boot, link lost, low
// battery, battery check, sleep, or requested with PLAY_PATTERN) override the
// Jetson while they play. The power switch puts the bracelet in low-power mode.
// The decisions live in the headers (controller, announcer, pattern_player,
// battery_monitor, button, power_mode, output); this file only connects them
// to the hardware.

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUdp.h>
#include <driver/gpio.h>
#include <esp_sleep.h>

#include "announcer.h"
#include "battery_level.h"
#include "battery_monitor.h"
#include "button.h"
#include "config.h"
#include "controller.h"
#include "debounce.h"
#include "output.h"
#include "pattern_player.h"
#include "patterns.h"
#include "power_mode.h"
#include "protocol.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "Missing include/secrets.h: copy include/secrets.example.h to include/secrets.h and fill in the hotspot name and password"
#endif

static Controller controller(BRACELET_SIDE, FW_VERSION_MAJOR, FW_VERSION_MINOR);
static Announcer announcer(ANNOUNCE_PERIOD_MS, Controller::DEFAULT_LINK_TIMEOUT_MS);
static PatternPlayer player;
static BatteryMonitor batteryMonitor(BATTERY_LOW_PCT, BATTERY_CLEAR_PCT, BATTERY_ALARM_REPEAT_MS);
static uint32_t lastBatteryCheckMs = 0;
static PressFilter buttonFilter(BUTTON_LOCKOUT_MS);
// Set by the button interrupt, cleared by serviceButton() in the loop.
static volatile bool buttonPressed = false;
static Debouncer powerSwitch(POWER_SWITCH_DEBOUNCE_MS);  // state: true = closed = low power
static PowerMode power(POWER_SLEEP_GRACE_MS);

// One parser per link: bytes from USB and Wi-Fi must never mix mid-frame.
static proto::Parser usbParser;
static proto::Parser wifiParser;

static WiFiUDP udp;
static bool udpOpen = false;
static const IPAddress JETSON_IP(JETSON_IP_OCTETS);

// --- motors ---------------------------------------------------------------

// arduino-esp32 3.x addresses PWM by pin; 2.x by channel.
static void motorsBegin() {
  // Release the pin latches set before deep sleep (no-op on a cold boot), so
  // PWM can drive the pins again.
  gpio_deep_sleep_hold_dis();
  for (uint8_t i = 0; i < proto::NUM_MOTORS; i++) gpio_hold_dis((gpio_num_t)MOTOR_PINS[i]);
  for (uint8_t i = 0; i < proto::NUM_MOTORS; i++) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcAttach(MOTOR_PINS[i], MOTOR_PWM_FREQ_HZ, MOTOR_PWM_RESOLUTION_BITS);
#else
    ledcSetup(i, MOTOR_PWM_FREQ_HZ, MOTOR_PWM_RESOLUTION_BITS);
    ledcAttachPin(MOTOR_PINS[i], i);
#endif
  }
}

// Write what each motor should do now to the PWM outputs: a playing pattern,
// otherwise the Jetson's command, unless in low-power mode (see output.h). Runs every loop, because a
// pattern changes with time; only pins whose value changed are written.
static void applyDuties() {
  static uint8_t written[proto::NUM_MOTORS];
  static bool anyWritten = false;
  for (uint8_t i = 0; i < proto::NUM_MOTORS; i++) {
    const uint8_t duty = outputDuty(player, controller, i, power.mode() != PowerMode::Mode::Normal);
    if (anyWritten && duty == written[i]) continue;
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcWrite(MOTOR_PINS[i], duty);
#else
    ledcWrite(i, duty);
#endif
    written[i] = duty;
  }
  anyWritten = true;
}

static void playPattern(patterns::Id id, uint32_t now) { player.play(patterns::get(id), now); }

// --- battery --------------------------------------------------------------

// Battery voltage in mV: the divider halves it, and the ADC is noisy, so
// several readings are averaged.
static uint32_t readBatteryMv() {
  uint32_t sumMv = 0;
  for (uint8_t i = 0; i < BATTERY_SAMPLES; i++) sumMv += analogReadMilliVolts(BATTERY_PIN);
  return sumMv / BATTERY_SAMPLES * BATTERY_DIVIDER;
}

static void serviceBattery(uint32_t now) {
  if (now - lastBatteryCheckMs < BATTERY_CHECK_MS) return;
  lastBatteryCheckMs = now;
  const uint8_t pct = battery::percentFromMv(readBatteryMv());
  if (batteryMonitor.update(pct, now)) playPattern(patterns::LOW_BATTERY, now);
}

// --- battery-check button --------------------------------------------------

// Interrupt handler: keep it tiny; the loop does the real work.
static void IRAM_ATTR onButtonIsr() { buttonPressed = true; }

static void buttonBegin() {
  // The PCB has a 10k pull-up; the internal one is a harmless backup.
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(BUTTON_PIN), onButtonIsr, FALLING);
}

// On a real press, pulse the motors once per started 25% of charge.
static void serviceButton(uint32_t now) {
  if (!buttonPressed) return;
  buttonPressed = false;
  if (digitalRead(BUTTON_PIN) != LOW) return;  // already high again: a glitch, not a press
  if (!buttonFilter.accept(now)) return;       // bounce from a press just handled
  const uint8_t pct = battery::percentFromMv(readBatteryMv());
  playPattern(patterns::batteryLevel(battery::pulsesForPercent(pct)), now);
}

// --- links ----------------------------------------------------------------

static void serviceUsb(uint32_t now) {
  uint8_t reply[proto::MAX_FRAME];
  while (Serial.available() > 0) {
    if (!usbParser.feed((uint8_t)Serial.read())) continue;
    size_t n = controller.handleFrame(usbParser.frame, now, reply);
    Serial.write(reply, n);
  }
}

static void sendUdp(const IPAddress &ip, uint16_t port, const uint8_t *data, size_t len) {
  udp.beginPacket(ip, port);
  udp.write(data, len);
  udp.endPacket();
}

static void wifiStart() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // power saving can delay incoming commands by ~100 ms or more
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

static void wifiStop() {
  if (udpOpen) {
    udp.stop();
    udpOpen = false;
  }
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

static void serviceWifi(uint32_t now) {
  // Open the UDP socket once Wi-Fi is up; drop it if the connection is lost
  // (auto-reconnect brings Wi-Fi back and this reopens it).
  bool connected = WiFi.status() == WL_CONNECTED;
  if (connected && !udpOpen) {
    udpOpen = udp.begin(UDP_PORT);
  } else if (!connected && udpOpen) {
    udp.stop();
    udpOpen = false;
  }
  if (!udpOpen) return;

  uint8_t packet[proto::MAX_FRAME];
  uint8_t reply[proto::MAX_FRAME];
  while (udp.parsePacket() > 0) {
    // Remember the sender before replying: beginPacket() overwrites remoteIP().
    IPAddress fromIp = udp.remoteIP();
    uint16_t fromPort = udp.remotePort();
    int len = udp.read(packet, sizeof(packet));  // bytes beyond one frame are dropped

    wifiParser.reset();  // one datagram = one frame
    for (int i = 0; i < len; i++) {
      if (!wifiParser.feed(packet[i])) continue;
      announcer.onLinkFrame(now);
      size_t n = controller.handleFrame(wifiParser.frame, now, reply);
      sendUdp(fromIp, fromPort, reply, n);
    }
  }

  if (announcer.shouldAnnounce(now)) {
    size_t n = controller.identityFrame(reply);
    sendUdp(JETSON_IP, UDP_PORT, reply, n);
  }
}

// --- power switch ---------------------------------------------------------

// A computer on USB (it is sending USB frames; a wall charger isn't).
static bool usbHost() { return HWCDC::isPlugged(); }

static bool powerSwitchClosed() { return digitalRead(POWER_SWITCH_PIN) == LOW; }

// Driving the pin as a plain GPIO also takes it away from UART0 TX.
static void ledBegin(bool on) {
  gpio_hold_dis((gpio_num_t)LED_PIN);  // release the deep-sleep latch (no-op on a cold boot)
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, on ? HIGH : LOW);
}

static void setLed(bool on) { digitalWrite(LED_PIN, on ? HIGH : LOW); }

static void enterStandby(uint32_t now) {
  playPattern(patterns::SLEEP, now);  // "got it"; Jetson strengths are ignored from now on
  setLed(false);
  wifiStop();
}

static void leaveStandby() {
  setLed(true);
  wifiStart();
}

// Deep sleep until the switch opens. Waking restarts the board from setup().
static void deepSleep() {
  player.stop();
  for (uint8_t i = 0; i < proto::NUM_MOTORS; i++) {
    // Turn PWM off and latch each motor pin LOW, so no motor runs while asleep.
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcDetach(MOTOR_PINS[i]);
#else
    ledcDetachPin(MOTOR_PINS[i]);
#endif
    pinMode(MOTOR_PINS[i], OUTPUT);
    digitalWrite(MOTOR_PINS[i], LOW);
    gpio_hold_en((gpio_num_t)MOTOR_PINS[i]);
  }
  setLed(false);
  gpio_hold_en((gpio_num_t)LED_PIN);
  gpio_deep_sleep_hold_en();
  Serial.flush();
  wifiStop();
  // R8 keeps the pin pulled up during sleep; opening the switch takes it HIGH.
  esp_deep_sleep_enable_gpio_wakeup(1ULL << POWER_SWITCH_PIN, ESP_GPIO_WAKEUP_GPIO_HIGH);
  esp_deep_sleep_start();
}

static void servicePowerSwitch(uint32_t now) {
  powerSwitch.update(powerSwitchClosed(), now);
  const PowerMode::Mode before = power.mode();
  const PowerMode::Mode mode = power.update(now, powerSwitch.state(), usbHost());
  if (mode == PowerMode::Mode::Sleeping) deepSleep();  // does not return
  if (mode == before) return;
  if (mode == PowerMode::Mode::Standby) enterStandby(now);
  if (mode == PowerMode::Mode::Normal) leaveStandby();
}

// --- main -----------------------------------------------------------------

void setup() {
  motorsBegin();
  applyDuties();  // all zero at boot

  Serial.begin(115200);  // baud is ignored on native USB
  // Don't block in Serial.write() when nothing reads the USB port -- that
  // would also stall the Wi-Fi link and the watchdog.
  Serial.setTxTimeoutMs(0);

  buttonBegin();

  // The PCB has a 10k pull-up; the internal one is a harmless backup.
  pinMode(POWER_SWITCH_PIN, INPUT_PULLUP);
  const uint32_t now = millis();
  const bool closed = powerSwitchClosed();
  powerSwitch = Debouncer(POWER_SWITCH_DEBOUNCE_MS, closed, now);
  ledBegin(!closed);

  if (closed) {
    // Powered up with the switch at low power: no Wi-Fi, no boot pattern. The
    // first loop enters standby (sleep buzz), then deep-sleeps after the grace period.
  } else {
    wifiStart();
    playPattern(patterns::BOOT, now);
  }
  lastBatteryCheckMs = now;  // first battery check 1 s from now, after the boot pattern
}

void loop() {
  uint32_t now = millis();
  servicePowerSwitch(now);
  const bool normal = power.mode() == PowerMode::Mode::Normal;

  serviceUsb(now);
  if (normal) serviceWifi(now);

  uint8_t requested;
  if (controller.takePatternRequest(requested)) {
    playPattern(static_cast<patterns::Id>(requested), now);  // id already checked by the controller
  }
  // Watchdog fired. In low power the link is off on purpose: stay quiet.
  if (controller.tick(now) && normal) playPattern(patterns::LINK_LOST, now);
  serviceBattery(now);
  serviceButton(now);

  player.update(now);
  applyDuties();
}

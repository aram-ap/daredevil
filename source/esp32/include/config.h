#pragma once

#include <stdint.h>

#include "protocol.h"

#ifndef BRACELET_SIDE
#error "BRACELET_SIDE must be set by the build (0 = left, 1 = right); see platformio.ini"
#endif

// 0.2: adds Wi-Fi with unsolicited IDENTITY announcements.
// 0.3: adds event vibration patterns, PLAY_PATTERN and battery monitoring.
// 0.4: low-battery alarm by percent (one 2 s pulse, repeated while low).
// 0.5: battery-check button; BATTERY_LEVEL_1..4 patterns (ids 3-6).
// 0.6: power switch low-power mode (standby / deep sleep); SLEEP pattern (id 7).
#define FW_VERSION_MAJOR 0
#define FW_VERSION_MINOR 6

// Motor pins from the wrist-module PCB (hardware/wrist_module, Rev A), which
// switches each motor through a ULN2003A:
//   motor 0 = MOT 1 = D1  = GPIO 3
//   motor 1 = MOT 2 = D2  = GPIO 4
//   motor 2 = MOT 3 = D5  = GPIO 7
//   motor 3 = MOT 4 = D10 = GPIO 10
//   (MOT 5 = D7 = GPIO 20 is on the PCB but unused while NUM_MOTORS is 4.)
// PLACEHOLDER: where each motor sits on the wrist is not decided yet.
static const uint8_t MOTOR_PINS[proto::NUM_MOTORS] = {3, 4, 7, 10};

// 20 kHz is above hearing, so the motors don't whine; 8 bits matches the
// 0..255 intensity byte in SET_MOTORS.
#define MOTOR_PWM_FREQ_HZ 20000
#define MOTOR_PWM_RESOLUTION_BITS 8

// Wi-Fi link. PLACEHOLDERS -- must match the Jetson hotspot and
// source/jetson/daredevil_link/udp.py. 10.42.0.1 is NetworkManager's usual
// address for the machine running a hotspot; check it on the Jetson.
#define JETSON_IP_OCTETS 10, 42, 0, 1
#define UDP_PORT 5005
#define ANNOUNCE_PERIOD_MS 1000

// Hotspot name and password live in secrets.h, which git ignores.

// Battery sense: the PCB's 100k/100k divider (R6/R7) feeds half the battery
// voltage to D0 (GPIO 2). GPIO 2 is a strapping pin; the divider holds it at
// about 2 V, which reads as "high" at reset, the normal boot setting.
#define BATTERY_PIN 2
#define BATTERY_DIVIDER 2     // battery mV = pin mV x 2
#define BATTERY_SAMPLES 8     // readings averaged per check (the ADC is noisy)
#define BATTERY_CHECK_MS 1000
// Millivolts become a charge percentage through the LiPo curve in
// battery_level.h. With USB plugged in the charger lifts the reading, so the
// percentage reads high while charging.
// The low-battery alarm plays below LOW_PCT, repeats every ALARM_REPEAT_MS while
// still low, and re-arms once the charge is back at or above CLEAR_PCT
// (see battery_monitor.h).
#define BATTERY_LOW_PCT 10
#define BATTERY_CLEAR_PCT 15
#define BATTERY_ALARM_REPEAT_MS (5UL * 60UL * 1000UL)  // 5 minutes

// Battery-check button: SW1 "TOGG BTN" on D4 (GPIO 6), to GND with the PCB's
// R5 10k pull-up, so LOW = pressed. A press (falling-edge interrupt) pulses the
// motors 1-4 times for the charge level. Presses within BUTTON_LOCKOUT_MS of
// the last accepted one are contact bounce and ignored (see button.h).
#define BUTTON_PIN 6
#define BUTTON_LOCKOUT_MS 250

// Power switch: SW2 "PWR SW" on D3 (GPIO 5), to GND with the PCB's R8 10k
// pull-up. It does NOT cut the battery; it is only an input. Closed (LOW) =
// low-power mode: motors ignore the Jetson and Wi-Fi turns off; after
// POWER_SLEEP_GRACE_MS with no computer on USB the board deep-sleeps, and
// opening the switch wakes it (a restart). See power_mode.h.
#define POWER_SWITCH_PIN 5
#define POWER_SWITCH_DEBOUNCE_MS 50
#define POWER_SLEEP_GRACE_MS 3000

// PWR LED: D6 (GPIO 21) through R1 180R to GND, HIGH = lit. On in normal mode,
// off in low power and held off during deep sleep. GPIO 21 is also UART0 TX,
// which idles HIGH, so the LED stays lit unless the firmware drives the pin
// (and the ROM boot log flickers it at reset).
#define LED_PIN 21

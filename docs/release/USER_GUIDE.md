# DareDevil 1.0: user guide

DareDevil is a wearable obstacle-detection aid for people who are blind or visually impaired. A depth camera on a chest harness watches the path ahead. Two bracelets vibrate to tell you that something is within 2 m, which side it is on, and how close it is.

DareDevil adds to a white cane or guide dog; it does not replace them. It looks ahead at chest height and does not detect drop-offs, stairs going down or anything behind you.

This guide has two parts:

- **[For the wearer](#for-the-wearer)**: putting it on, what the vibrations mean, and charging.
- **[For the helper](#for-the-helper)**: the person who sets the system up and fixes problems. Installation is in [INSTALL.md](INSTALL.md).

## For the wearer

### What you wear

| Part | Where | What it does |
| --- | --- | --- |
| Chest harness | On your chest, camera facing forward | Holds the Jetson computer, the depth camera and its battery |
| Left bracelet | Left wrist | Vibrates for obstacles on your left and ahead |
| Right bracelet | Right wrist | Vibrates for obstacles on your right and ahead |

Each bracelet has four vibration motors: two outer motors and two inner motors.

### Telling the bracelets apart

Each bracelet enclosure has braille markers that tell left from right by touch. You can also check by pressing the button on the bracelet (see [Checking the battery](#checking-the-battery)). Both bracelets answer the same way, so the markers are the way to tell which is which.

If the bracelets are swapped, obstacles on your left are felt on your right wrist.

### Putting it on

1. Put on the chest harness with the camera at chest height, level and facing straight ahead. The software assumes the camera is about 1.35 m above the floor. If yours is much higher or lower, ask your helper to set the height (see [Camera height](#camera-height)).
2. Put the left bracelet on your left wrist and the right bracelet on your right wrist.
3. Switch on both bracelets with their power switches. Each one gives **two soft pulses**: it is on.
4. Switch on the harness. The system is ready in about 1 to 2 minutes. You feel nothing until an obstacle comes within range.

### What the vibrations mean

| You feel | It means |
| --- | --- |
| Nothing | No obstacle within 2 m, or the system is still starting |
| Outer motors of the **left** bracelet | Obstacle on your left |
| Outer motors of the **right** bracelet | Obstacle on your right |
| Inner motors of **both** bracelets | Obstacle straight ahead |
| Vibration getting stronger | The obstacle is getting closer |

The camera's view is split into three equal parts: left, center (ahead) and right. Each part is felt on its own motors, so you can feel an obstacle on the left and one ahead at the same time.

How strength relates to distance:

| Distance to the obstacle | Strength |
| --- | --- |
| More than 2 m | Off |
| 2 m to 1.5 m | Weak, about 20% |
| 1.3 m to 0.6 m | Rises quickly, from about 25% to 90%, so you notice the obstacle coming closer |
| 0.5 m to 0.35 m | Nearly full, full strength at 0.35 m or closer |

A vibration starts only after an obstacle has been seen in 3 frames in a row (0.2 s), so a hand moving past the camera does not set it off. Your own hands and the top of your cane close to your body are ignored, and so is the floor.

### Warnings

| You feel | It means | What to do |
| --- | --- | --- |
| Two soft pulses | The bracelet just switched on | Nothing |
| One **sweep** across the four motors | The bracelet lost contact with the harness for more than half a second. Silence after this does **not** mean the path is clear | Stop and rely on your cane. Ask your helper to check the harness |
| One **long, strong pulse (2 s)**, repeated every 5 minutes | The bracelet battery is below 10% | Charge the bracelet soon |

### Checking the battery

Press the button on a bracelet. It pulses 1 to 4 times:

| Pulses | Charge |
| --- | --- |
| 1 | Up to 25% |
| 2 | 25% to 50% |
| 3 | 50% to 75% |
| 4 | 75% to 100% |

While the bracelet is plugged in to charge, the reading comes out higher than the real charge.

### Charging

- **Bracelets:** plug a USB-C cable into the bracelet. The charge reading is approximate. The battery curve has not been checked against a meter.
- **Harness:** charge the harness battery as its maker recommends.

### Switching off

Switch off the harness and both bracelets. If the harness goes off first, the bracelets play the link-lost sweep once. That is expected.

## For the helper

### Daily use

The software starts by itself when the harness is switched on. It runs as the systemd service `daredevil-haptics`.

| Task | Command (on the Jetson, in the `daredevil` folder) |
| --- | --- |
| Is it running? | `tools/install_haptics_service.sh status` |
| Watch what it sees | `tools/install_haptics_service.sh logs` |
| Stop it | `sudo systemctl stop daredevil-haptics` |
| Start it | `sudo systemctl start daredevil-haptics` |
| Restart it | `sudo systemctl restart daredevil-haptics` |

While it runs, the log prints one line per frame, for example:

```
Pitch: -4.2° | L: infm [----------]   0% | C:1.20m [###-------]  32% | R: infm [----------]   0% | bracelets: left+right
```

`Pitch` is the camera tilt from the IMU. `L`, `C` and `R` are the confirmed distances in each zone (`inf` = nothing within 2 m). The bars and percentages are the vibration strengths, and `bracelets` lists the connected bracelets.

### Camera height

The floor is removed using the camera's height and its tilt from the IMU. If the camera is not about 1.35 m above the floor, the floor may cause alerts, or low obstacles may be missed. Reinstall the service with the measured height in metres:

```bash
sudo tools/install_haptics_service.sh install --cam-height 1.2
```

### Testing the bracelets without the camera

Stop the service, run the mock sweep, then start the service again:

```bash
sudo systemctl stop daredevil-haptics
```

```bash
tools/start_haptics.sh --mock
```

```bash
sudo systemctl start daredevil-haptics
```

A pretend obstacle moves from 2.5 m to 0.35 m in the left zone, then the center, then the right. The wearer should feel the vibration grow on the matching motors.

Other tools in `source/jetson` (stop the service first, since they use the same UDP port):

```bash
cd source/jetson && python3 -m examples.check_bracelets --wifi
```

```bash
cd source/jetson && python3 -m examples.motor_sweep --wifi
```

```bash
cd source/jetson && python3 -m examples.play_pattern link_lost --wifi
```

- `check_bracelets` lists any setup problem with its fix, then buzzes left and then right.
- `motor_sweep` runs each motor in turn and reports lost messages.
- `play_pattern` plays a warning pattern so the wearer can learn it. The patterns are `boot`, `link_lost`, `low_battery` and `battery_level_1` to `battery_level_4`.

### Re-flashing or replacing a bracelet

Follow [INSTALL.md, section 2](INSTALL.md#2-the-bracelets-firmware). Flash one bracelet as `left` and the other as `right`. Two bracelets on the same side cannot both be used: `check_bracelets` reports this and prints the command to fix it.

### Troubleshooting

| Problem | Likely cause and fix |
| --- | --- |
| No vibration at all, no boot pulses | Bracelet switched off or battery flat. Charge it |
| Boot pulses, then nothing, and the log shows `bracelets: none` | The bracelet is not on the hotspot. Check the hotspot is up (`nmcli connection show --active`) and the bracelet's `secrets.h` matches it |
| One bracelet works, the other never connects | Run `check_bracelets --wifi`. It may be flashed as the same side as the other one |
| Repeated link-lost sweeps | The service stopped or crashed. It restarts itself after 5 s. Check `tools/install_haptics_service.sh logs` |
| Constant vibration with nothing in front | Camera tilted down at the floor, or wrong `--cam-height` |
| Log says `IMU unavailable: running depth-only` | The program keeps working with a fixed pitch. Unplug and reconnect the camera, then restart the service |

## Limits of version 1.0

- Range is 0.35 m to 2 m, by design for indoor navigation.
- It sees only what is in front of the camera at chest height. It does not detect drop-offs, stairs going down, or objects behind or above the camera's view.
- False and missed alerts have not been measured on a full test course yet (story OA-3).
- Motor positions on the wrist and the warning patterns are first choices, still being tuned with wearers.

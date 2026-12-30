# AMPINEL USB reports

Unofficial notes from firmware 1004. USB ID `0c70:f015`.

| Interface | Purpose |
|---|---|
| Vendor HID (usage page `0xFF00`) | Status reports |
| HID keyboard | Alarm hotkeys |

The status report is input report `0x01`, 544 bytes, about two per second.
Values are unsigned 16-bit big-endian. Offsets count from the report ID byte.

| Offset | Content | Unit | Confidence |
|---|---|---|---|
| `0x03` | Serial number (4 bytes) | | likely, same place as other Aquacomputer devices |
| `0x0D` | Firmware version | | likely |
| `0x6F` | Current, lines 1–6 | 1 mA | confirmed: current × voltage = power |
| `0x7B` | Voltage, lines 1–6 | 1 mV | confirmed |
| `0x87` | Second voltage per line, slightly lower | 1 mV | likely the other side of the balancer |
| `0x93` | Power, lines 1–6 | 10 mW | confirmed |
| `0xAB` | Balancer resistance, lines 1–6 | 1 mΩ | likely: rests at 5, the manual's minimum |
| `0xD9`, `0xDB`, `0xDD` | Temperatures | 0.01 °C | plausible; which sensor is which is unknown |

`0x7FFF` marks a sensor that is not connected.

## Open questions

- Where is the alarm level? No alarm occurred in any capture.
- Line 6 carried the most current under load but its resistance never left 5 mΩ.
- Resistance also rose (up to 8) at about 4 A per line, although balancing is described
  as starting at 7.5 A.

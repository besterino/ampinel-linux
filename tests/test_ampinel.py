import os
import struct
import tempfile
import unittest

from ampinel import REPORT_SIZE, decode
from ampinel_overlay import Alarm, drop_target, is_key_press, load_position, save_position


def report(**fields):
    data = bytearray(REPORT_SIZE)
    data[0] = 1
    for offset, values in fields.values():
        struct.pack_into(f">{len(values)}H", data, offset, *values)
    return bytes(data)


class DecodeTest(unittest.TestCase):
    def test_values(self):
        v = decode(report(amps=(0x6F, [856, 838, 765, 864, 974, 981]),
                          volts=(0x7B, [11939] * 6),
                          watts=(0x93, [1021] * 6),
                          temps=(0xD9, [3932, 3769, 0x7FFF])))
        self.assertEqual(v["amps"][0], 0.856)
        self.assertEqual(v["volts"][5], 11.939)
        self.assertEqual(v["watts"][0], 10.21)
        self.assertEqual(v["temps"], [39.32, 37.69])


class AlarmTest(unittest.TestCase):
    high = [4, 4, 4, 4, 4, 9.5]
    low = [4] * 6

    def test_needs_sustained_current(self):
        alarm = Alarm(9.2, 2)
        alarm.update(self.high, 0)
        alarm.update(self.low, 1.5)
        alarm.update(self.high, 2)
        alarm.update(self.high, 3.5)
        self.assertFalse(alarm.active(3.5))
        alarm.update(self.high, 4)
        self.assertTrue(alarm.active(4))
        self.assertIn("LINE 6", alarm.text)

    def test_holds_then_clears(self):
        alarm = Alarm(9.2, 0)
        alarm.update(self.high, 0)
        self.assertTrue(alarm.active(9))
        self.assertFalse(alarm.active(10))

    def test_hotkey(self):
        self.assertTrue(is_key_press(bytes([1, 0, 0, 4, 0, 0, 0, 0])))
        self.assertFalse(is_key_press(bytes([1] + [0] * 8)))
        self.assertFalse(is_key_press(bytes([2, 0, 0, 4])))


class PositionTest(unittest.TestCase):
    def test_round_trip_and_bad_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "sub", "position.json")
            self.assertIsNone(load_position(path))
            save_position("DP-1", 120, 340, path)
            self.assertEqual(load_position(path), ("DP-1", 120, 340))
            with open(path, "w") as f:
                f.write("broken")
            self.assertIsNone(load_position(path))


class DropTest(unittest.TestCase):
    screens = [(0, 0, 1920, 1080), (1920, 0, 2560, 1440)]
    size = (260, 46)

    def test_same_screen_keeps_position(self):
        self.assertEqual(drop_target(self.screens, 0, 100, 200, self.size, (10, 10), (10, 10)),
                         (0, 100, 200))

    def test_released_over_other_screen(self):
        # Overlay at the right edge of screen 0, pointer dragged 500 px past it
        index, top, right = drop_target(self.screens, 0, 100, 0, self.size, (760, 10), (10, 10))
        self.assertEqual((index, top), (1, 100))
        self.assertEqual(right, 1810)

    def test_released_outside_all_screens(self):
        self.assertEqual(drop_target(self.screens, 0, 100, 0, self.size, (10, 5000), (10, 10)),
                         (0, 100, 0))


if __name__ == "__main__":
    unittest.main()

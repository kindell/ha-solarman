"""Regression test: Sofar G3 HYD timed charge/discharge times are byte-packed.

The inverter stores each time in one register as hour in the high byte and
minute in the low byte (hour * 0x100 + minute). Without `dec: 0x100` the time
platform decodes with the default divisor 100, so 0x1600 (22:00) reads as
"56:32" and fails, and writes of e.g. 08:03 are sent as 803 (= 03:35).
See issue #698 ("48:64" = 0x1300 = 19:00).

Runs with the standard library only:  python3 -m unittest discover tests
"""
import pathlib
import re
import unittest

PROFILE = pathlib.Path(__file__).resolve().parents[1] / "custom_components/solarman/inverter_definitions/sofar_g3hyd.yaml"
NAMES = ["Timed Charge Start", "Timed Charge End", "Timed Discharge Start", "Timed Discharge End"]


def item_block(text, name):
    m = re.search(rf"- name: \"?{re.escape(name)}\"?\n((?:\s{{8}}.*\n)+)", text)
    assert m, f"{name} not found in profile"
    return m.group(1)


def divisor(block):
    m = re.search(r"^\s+dec:\s*(\S+)", block, re.M)
    return int(m.group(1), 0) if m else 100  # parser/time.py default


def decode(raw, d):  # mirrors parser.try_parse_time for a single register
    high, low = divmod(raw, d)
    return f"{int(high):02d}:{int(low):02d}"


def encode(hour, minute, d):  # mirrors time.SolarmanTimeEntity._to_native_value
    return hour * d + minute


class SofarG3HydTimeEncoding(unittest.TestCase):
    def setUp(self):
        self.text = PROFILE.read_text()

    def test_time_registers_are_byte_packed(self):
        for name in NAMES:
            with self.subTest(name=name):
                self.assertEqual(divisor(item_block(self.text, name)), 0x100)

    def test_decodes_values_read_from_a_real_inverter(self):
        d = divisor(item_block(self.text, "Timed Charge Start"))
        # read from a Sofar HYD 20KTL G3, registers 0x1113-0x1116
        for raw, expected in [(0x1600, "22:00"), (0x051E, "05:30"), (0x0600, "06:00"), (0x1500, "21:00"), (4864, "19:00")]:
            with self.subTest(raw=hex(raw)):
                self.assertEqual(decode(raw, d), expected)

    def test_write_round_trips(self):
        d = divisor(item_block(self.text, "Timed Charge Start"))
        for hour, minute in [(0, 0), (8, 3), (8, 35), (22, 0), (23, 59)]:
            with self.subTest(time=f"{hour:02d}:{minute:02d}"):
                self.assertEqual(decode(encode(hour, minute, d), d), f"{hour:02d}:{minute:02d}")


if __name__ == "__main__":
    unittest.main()

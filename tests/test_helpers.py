import unittest

from src.android_desktop_control import parse_devices, parse_mdns_services, parse_music_volume, validate_endpoint


class HelperTests(unittest.TestCase):
    def test_devices_ignores_header_and_keeps_states(self):
        rows = parse_devices("List of devices attached\nABC123 device product:x model:y\nZX unauthorized\nOFF offline\n")
        self.assertEqual(rows, [("ABC123", "device", "product:x model:y"), ("ZX", "unauthorized", ""), ("OFF", "offline", "")])

    def test_mdns_picks_connection_and_pairing_services(self):
        rows = parse_mdns_services("List of discovered services\nphone _adb-tls-connect._tcp. 192.168.1.20:37123\nphone _adb-tls-pairing._tcp. 192.168.1.20:42000\n")
        self.assertEqual([row[:2] for row in rows], [("_adb-tls-connect._tcp.", "192.168.1.20:37123"), ("_adb-tls-pairing._tcp.", "192.168.1.20:42000")])

    def test_volume_parse_and_clamp(self):
        self.assertEqual(parse_music_volume("STREAM_MUSIC: Min: 0, Max: 25, Current: 31"), (25, 25))
        self.assertIsNone(parse_music_volume("no audio streams"))

    def test_valid_endpoint(self):
        self.assertEqual(validate_endpoint(" 192.168.1.8:5555 "), "192.168.1.8:5555")
        self.assertEqual(validate_endpoint("phone.local:37123"), "phone.local:37123")
        self.assertEqual(validate_endpoint("[2001:db8::1]:5555"), "[2001:db8::1]:5555")

    def test_rejects_ranges_shell_text_and_bad_ports(self):
        for value in ("192.168.1.1-254:5555", "host;whoami:5555", "192.168.1.2:0", "192.168.1.2:65536", "192.168.1.2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_endpoint(value)


if __name__ == "__main__":
    unittest.main()

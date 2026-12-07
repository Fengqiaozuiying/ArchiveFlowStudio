import socket
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.gui.sticky.sticky_settings_view import scan_net_interfaces


def _address(family, address):
    return SimpleNamespace(family=family, address=address)


class ScanNetInterfacesTests(unittest.TestCase):

    def test_lists_only_up_interfaces_with_usable_ip_addresses(self):
        addresses = {
            "Ethernet": [
                _address(socket.AF_INET, "127.0.0.1"),
                _address(socket.AF_INET, "192.168.1.20"),
            ],
            "Wi-Fi": [
                _address(socket.AF_INET, "10.0.0.5"),
            ],
            "Loopback": [
                _address(socket.AF_INET, "127.0.0.1"),
                _address(socket.AF_INET6, "::1"),
            ],
            "Link-local virtual adapter": [
                _address(socket.AF_INET, "169.254.10.2"),
            ],
            "Disconnected": [
                _address(socket.AF_INET, "172.16.0.2"),
            ],
        }
        stats = {
            "Ethernet": SimpleNamespace(isup=True),
            "Wi-Fi": SimpleNamespace(isup=True),
            "Loopback": SimpleNamespace(isup=True),
            "Link-local virtual adapter": SimpleNamespace(isup=True),
            "Disconnected": SimpleNamespace(isup=False),
        }

        with patch("psutil.net_if_addrs", return_value=addresses), patch(
                "psutil.net_if_stats", return_value=stats):
            interfaces = scan_net_interfaces()

        self.assertEqual(interfaces, [
            {
                "name": "Ethernet",
                "display": "Ethernet",
                "ipv4": "192.168.1.20",
            },
            {
                "name": "Wi-Fi",
                "display": "Wi-Fi",
                "ipv4": "10.0.0.5",
            },
        ])

    def test_returns_empty_when_no_external_interface_is_available(self):
        addresses = {
            "Loopback": [_address(socket.AF_INET, "127.0.0.1")],
        }
        stats = {"Loopback": SimpleNamespace(isup=True)}

        with patch("psutil.net_if_addrs", return_value=addresses), patch(
                "psutil.net_if_stats", return_value=stats):
            interfaces = scan_net_interfaces()

        self.assertEqual(interfaces, [])


if __name__ == "__main__":
    unittest.main()

import json
import socket
import threading
import time
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.models.enums import TaskStatus
from src.models.settings import GlobalSettings
from src.network.lan_sharing import (LanSharingService, SharingNetwork,
                                     _derive_fernet,
                                     available_sharing_networks)

_RUN_SHARING_SERVICE = LanSharingService._run


class LanSharingTests(unittest.TestCase):

    def setUp(self):
        worker_patch = patch.object(
            LanSharingService, "_run",
            lambda service, udp_socket, stop_event: stop_event.wait())
        worker_patch.start()
        self.addCleanup(worker_patch.stop)
        self.settings = GlobalSettings(
            web_data_sharing_enabled=False,
            web_data_sharing_port=0,
            web_data_sharing_secret="shared-secret-123",
        )
        self.service = LanSharingService()
        ok, message = self.service.configure(self.settings)
        self.assertTrue(ok, message)

    def tearDown(self):
        self.service.stop()

    @staticmethod
    def _payload(**overrides):
        payload = {
            "version": 1,
            "node_id": "remote-node",
            "boot_id": "remote-boot",
            "sequence": 1,
            "name": "Office PC",
            "sent_at": time.time(),
            "cpu_percent": 20.0,
            "memory_percent": 40.0,
            "drives": [{"device": "C:", "total": 1000, "used": 250}],
            "task_status": TaskStatus.RUNNING.value,
        }
        payload.update(overrides)
        return payload

    def test_listener_remains_active_when_local_sending_is_disabled(self):
        self.assertIsNotNone(self.service.bound_port)
        self.assertIsNotNone(self.service._socket)
        self.assertTrue(self.service._thread.is_alive())
        self.assertFalse(self.service._config.enabled)

    def test_empty_password_stops_receiving(self):
        self.settings.web_data_sharing_secret = ""

        ok, message = self.service.configure(self.settings)

        self.assertTrue(ok, message)
        self.assertIsNone(self.service.bound_port)
        self.assertIsNone(self.service._socket)
        self.assertIsNone(self.service._thread)

    def test_password_of_12_characters_is_accepted(self):
        self.settings.web_data_sharing_secret = "123456789012"

        ok, message = self.service.configure(self.settings)

        self.assertTrue(ok, message)
        self.assertIsNotNone(self.service.bound_port)
        self.assertIsNotNone(self.service._socket)

    def test_password_shorter_than_12_characters_is_rejected(self):
        self.settings.web_data_sharing_secret = "12345678901"

        ok, message = self.service.configure(self.settings)

        self.assertFalse(ok)
        self.assertIn("大于等于12", message)
        self.assertIsNone(self.service.bound_port)
        self.assertIsNone(self.service._socket)

    def test_available_sharing_networks_lists_active_ipv4_broadcasts(self):
        addresses = {
            "Ethernet": [
                SimpleNamespace(
                    family=socket.AF_INET,
                    address="192.168.25.10",
                    netmask="255.255.255.0",
                    broadcast=None,
                ),
                SimpleNamespace(
                    family=socket.AF_INET,
                    address="127.0.0.1",
                    netmask="255.0.0.0",
                    broadcast=None,
                ),
            ],
            "Disconnected": [
                SimpleNamespace(
                    family=socket.AF_INET,
                    address="10.0.0.5",
                    netmask="255.255.255.0",
                    broadcast=None,
                ),
            ],
        }
        stats = {
            "Ethernet": SimpleNamespace(isup=True),
            "Disconnected": SimpleNamespace(isup=False),
        }
        with patch("src.network.lan_sharing.psutil.net_if_addrs",
                   return_value=addresses), patch(
                       "src.network.lan_sharing.psutil.net_if_stats",
                       return_value=stats):
            networks = available_sharing_networks()

        self.assertEqual(networks, [
            SharingNetwork("Ethernet", "192.168.25.10", "192.168.25.255")
        ])

    def test_selected_sharing_network_updates_sender_only(self):
        networks = [
            SharingNetwork("Ethernet", "192.0.2.10", "192.0.2.255"),
            SharingNetwork("Wi-Fi", "198.51.100.10", "198.51.100.255"),
        ]
        sender = SimpleNamespace(close=lambda: None)
        receiver = self.service._socket
        self.settings.web_data_sharing_network_ip = networks[1].address
        with patch("src.network.lan_sharing.available_sharing_networks",
                   return_value=networks), patch.object(
                       LanSharingService, "_create_send_socket",
                       return_value=sender) as create_sender:
            ok, message = self.service.configure(self.settings)

        self.assertTrue(ok, message)
        create_sender.assert_called_once_with(networks[1].address)
        self.assertIs(self.service._socket, receiver)
        self.assertIs(self.service._send_socket, sender)
        self.assertEqual(self.service._config.network_broadcast,
                         networks[1].broadcast)

    def test_sender_broadcasts_to_selected_subnet(self):
        stop_event = threading.Event()

        def receive_once(_size):
            stop_event.set()
            raise socket.timeout

        receiver = SimpleNamespace(recvfrom=receive_once)
        sender = SimpleNamespace(sendto=Mock())
        config = replace(
            self.service._config,
            enabled=True,
            network_ip="192.168.25.10",
            network_broadcast="192.168.25.255")
        cipher = SimpleNamespace(encrypt=lambda _payload: b"encrypted")

        with patch.object(self.service, "_config", config), patch.object(
                self.service, "_cipher", cipher), patch.object(
                    self.service, "_send_socket", sender), patch.object(
                        self.service, "_bound_port", 8765), patch.object(
                            self.service, "_collect_data", return_value={}):
            _RUN_SHARING_SERVICE(self.service, receiver, stop_event)

        sender.sendto.assert_called_once_with(
            b"encrypted", ("192.168.25.255", 8765))

    def test_sending_toggle_applies_without_rebinding_receiver(self):
        bound_port = self.service.bound_port
        self.settings.web_data_sharing_enabled = True

        ok, message = self.service.configure(self.settings)

        self.assertTrue(ok, message)
        self.assertEqual(self.service.bound_port, bound_port)
        self.assertTrue(self.service._config.enabled)

        self.settings.web_data_sharing_enabled = False
        ok, message = self.service.configure(self.settings)

        self.assertTrue(ok, message)
        self.assertEqual(self.service.bound_port, bound_port)
        self.assertTrue(self.service._thread.is_alive())
        self.assertFalse(self.service._config.enabled)

    def test_matching_password_decrypts_and_accepts_peer(self):
        cipher = _derive_fernet(self.settings.web_data_sharing_secret)
        encrypted = cipher.encrypt(json.dumps(self._payload()).encode("utf-8"))

        self.service._accept_payload(encrypted, "192.168.1.25")

        peer = self.service.snapshot()["remote-node"]
        self.assertEqual(peer["boot_id"], "remote-boot")
        self.assertEqual(peer["drives"][0]["device"], "C:")
        self.assertEqual(peer["task_status"], TaskStatus.RUNNING.value)

    def test_wrong_password_is_rejected(self):
        cipher = _derive_fernet("different-secret-456")
        encrypted = cipher.encrypt(json.dumps(self._payload()).encode("utf-8"))

        self.service._accept_payload(encrypted, "192.168.1.25")

        self.assertEqual(self.service.snapshot(), {})

    def test_payload_requires_boot_id_and_finite_metrics(self):
        self.assertIsNone(
            self.service._validate_payload(
                self._payload(boot_id=""), "192.168.1.25"))
        self.assertIsNone(
            self.service._validate_payload(
                self._payload(cpu_percent=float("nan")), "192.168.1.25"))

    def test_payload_allows_lan_clock_skew_within_peer_timeout(self):
        payload = self._payload(sent_at=time.time() - 240)
        self.assertIsNotNone(
            self.service._validate_payload(payload, "192.168.1.25"))
        payload = self._payload(sent_at=time.time() - 301)
        self.assertIsNone(
            self.service._validate_payload(payload, "192.168.1.25"))

    def test_collected_payload_contains_a_valid_boot_id(self):
        with patch.object(self.service, "_collect_drives", return_value=[]), \
                patch("src.network.lan_sharing.psutil.cpu_percent",
                      return_value=20.0), \
                patch("src.network.lan_sharing.psutil.virtual_memory",
                      return_value=SimpleNamespace(percent=30.0)):
            payload = self.service._collect_data(self.service._config)

        self.assertTrue(payload["boot_id"])
        self.assertIsNotNone(
            self.service._validate_payload(payload, "192.168.1.25"))

    def test_collected_payload_contains_selected_task_status(self):
        self.settings.web_data_sharing_task_id = "task-1"
        ok, message = self.service.configure(self.settings)
        self.assertTrue(ok, message)
        self.service.set_task_status("task-1", TaskStatus.PAUSING)

        with patch.object(self.service, "_collect_drives", return_value=[]), \
                patch("src.network.lan_sharing.psutil.cpu_percent",
                      return_value=20.0), \
                patch("src.network.lan_sharing.psutil.virtual_memory",
                      return_value=SimpleNamespace(percent=30.0)):
            payload = self.service._collect_data(self.service._config)

        self.assertEqual(payload["task_status"], TaskStatus.PAUSING.value)

    def test_unknown_task_status_is_not_displayed(self):
        for value in ("unknown", ["running"], {"state": "running"}):
            with self.subTest(value=value):
                peer = self.service._validate_payload(
                    self._payload(task_status=value), "192.168.1.25")
                self.assertIsNotNone(peer)
                self.assertIsNone(peer["task_status"])

    def test_peer_is_removed_after_five_minutes_without_updates(self):
        cipher = _derive_fernet(self.settings.web_data_sharing_secret)
        encrypted = cipher.encrypt(json.dumps(self._payload()).encode("utf-8"))
        self.service._accept_payload(encrypted, "192.168.1.25")
        self.service._peers["remote-node"]["_last_received"] -= 301

        self.service._expire_peers(time.monotonic())

        self.assertEqual(self.service.snapshot(), {})

    def test_restarted_peer_replaces_its_old_node_id(self):
        cipher = _derive_fernet(self.settings.web_data_sharing_secret)
        first = cipher.encrypt(json.dumps(self._payload()).encode("utf-8"))
        restarted = cipher.encrypt(
            json.dumps(self._payload(node_id="new-node",
                                     boot_id="new-boot",
                                     sequence=0)).encode("utf-8"))
        self.service._accept_payload(first, "192.168.1.25")
        self.service._accept_payload(restarted, "192.168.1.25")

        self.assertEqual(list(self.service.snapshot()), ["new-node"])

    def test_restarted_peer_can_restart_sequence_with_new_boot_id(self):
        cipher = _derive_fernet(self.settings.web_data_sharing_secret)
        first = cipher.encrypt(
            json.dumps(self._payload(sequence=59)).encode("utf-8"))
        restarted = cipher.encrypt(
            json.dumps(self._payload(boot_id="new-boot",
                                     sequence=0)).encode("utf-8"))
        self.service._accept_payload(first, "192.168.1.25")
        self.service._accept_payload(restarted, "192.168.1.25")

        peer = self.service.snapshot()["remote-node"]
        self.assertEqual(peer["boot_id"], "new-boot")
        self.assertEqual(peer["sequence"], 0)


if __name__ == "__main__":
    unittest.main()

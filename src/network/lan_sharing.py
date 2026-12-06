"""Authenticated, encrypted one-way LAN telemetry broadcasts."""

import base64
import ipaddress
import json
import logging
import math
import platform
import socket
import threading
import time
import uuid
from dataclasses import dataclass, replace
from typing import Any, Optional

import psutil
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from PySide6.QtCore import QObject, Signal

from ..models.enums import TaskStatus

_LOG = logging.getLogger("LanSharing")
_KEY_SALT = b"LogFiles_Auto_CleanZip.LanSharing.v1"
_KEY_ITERATIONS = 310_000
_MAX_DATAGRAM_SIZE = 32 * 1024
_PEER_TIMEOUT_SECONDS = 300
_MAX_PACKET_CLOCK_SKEW_SECONDS = 300
_MAX_PEERS = 256
_TASK_STATUS_VALUES = frozenset(status.value for status in TaskStatus)


def _derive_fernet(secret: str) -> Optional[Fernet]:
    if not secret:
        return None
    key_material = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_KEY_SALT,
        iterations=_KEY_ITERATIONS,
    ).derive(secret.encode("utf-8"))
    return Fernet(base64.urlsafe_b64encode(key_material))


@dataclass(frozen=True)
class SharingConfig:
    enabled: bool
    port: int
    name: str
    task_status_id: str
    drive: str
    sticky_drives: tuple[str, ...]
    secret: str
    network_ip: str
    network_broadcast: str

    @classmethod
    def from_settings(cls, settings: Any) -> "SharingConfig":
        return cls(
            enabled=bool(settings.web_data_sharing_enabled),
            port=int(settings.web_data_sharing_port),
            name=str(settings.web_data_sharing_name or "").strip()[:80],
            task_status_id=str(settings.web_data_sharing_task_id or ""),
            drive=str(settings.web_data_sharing_drive or "sticky"),
            sticky_drives=tuple(settings.sticky_drives_enabled or ()),
            secret=str(settings.web_data_sharing_secret or ""),
            network_ip=str(
                getattr(settings, "web_data_sharing_network_ip", "") or ""),
            network_broadcast="",
        )


@dataclass(frozen=True)
class SharingNetwork:
    name: str
    address: str
    broadcast: str


def available_sharing_networks() -> list[SharingNetwork]:
    try:
        interfaces = psutil.net_if_addrs()
        interface_stats = psutil.net_if_stats()
    except (OSError, psutil.Error) as exc:
        _LOG.warning("Could not enumerate sharing network interfaces: %s",
                     exc)
        return []

    networks = []
    for name, addresses in interfaces.items():
        stats = interface_stats.get(name)
        if stats is not None and not stats.isup:
            continue
        for address in addresses:
            if address.family != socket.AF_INET or not address.netmask:
                continue
            try:
                interface = ipaddress.IPv4Interface(
                    f"{address.address}/{address.netmask}")
            except ValueError:
                continue
            if (interface.ip.is_loopback or interface.ip.is_unspecified
                    or interface.ip.is_multicast):
                continue
            networks.append(
                SharingNetwork(name, str(interface.ip),
                               str(interface.network.broadcast_address)))

    return sorted(networks,
                  key=lambda network: (network.name.casefold(),
                                       ipaddress.IPv4Address(network.address)))


class LanSharingService(QObject):
    """Receive peer updates with a password; the enabled setting controls sending."""

    peers_changed = Signal(object)
    status_changed = Signal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock = threading.RLock()
        self._socket: Optional[socket.socket] = None
        self._send_socket: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._task_status: Optional[str] = None
        self._stop_event: Optional[threading.Event] = None
        self._config: Optional[SharingConfig] = None
        self._cipher: Optional[Fernet] = None
        self._peers: dict[str, dict] = {}
        self._node_id = str(uuid.uuid4())
        self._boot_id = str(uuid.uuid4())
        self._sequence = 0
        self._bound_port: Optional[int] = None

    @property
    def bound_port(self) -> Optional[int]:
        return self._bound_port

    def configure(self, settings: Any) -> tuple[bool, str]:
        """Apply settings immediately; reception needs a configured password."""
        try:
            config = SharingConfig.from_settings(settings)
            networks = available_sharing_networks()
            selected_network = next(
                (network for network in networks
                 if network.address == config.network_ip),
                networks[0] if networks else None)
            config = replace(
                config,
                network_ip=(selected_network.address
                            if selected_network else ""),
                network_broadcast=(selected_network.broadcast
                                   if selected_network else
                                   "255.255.255.255"))
            if not 1024 <= config.port <= 65535 and config.port != 0:
                return False, self.tr("共享端口必须在 1024 到 65535 之间。")
            if config.secret and len(config.secret) < 12:
                self.stop()
                return False, self.tr("共享口令需要大于等于12字符。")
            if len(config.secret) > 1024:
                return False, self.tr("共享口令长度不能超过 1024 个字符。")
            if not config.secret:
                self.stop()
                return True, ""
            cipher = _derive_fernet(config.secret)
        except (AttributeError, TypeError, ValueError, UnicodeError) as exc:
            return False, self.tr("共享设置无效：%1").replace("%1", str(exc))

        with self._lock:
            old_config = self._config
            current_socket = self._socket
        if (current_socket is not None and old_config is not None
                and config.port == old_config.port):
            new_send_socket = None
            if config.network_ip != old_config.network_ip:
                try:
                    new_send_socket = self._create_send_socket(
                        config.network_ip)
                except OSError as exc:
                    return False, self.tr(
                        "无法绑定共享网段 %1：%2").replace(
                            "%1", config.network_ip).replace("%2", str(exc))

            with self._lock:
                if config.task_status_id != old_config.task_status_id:
                    self._task_status = None
                secret_changed = config.secret != old_config.secret
                old_send_socket = None
                if new_send_socket is not None:
                    old_send_socket = self._send_socket
                    self._send_socket = new_send_socket
                self._config = config
                self._cipher = cipher
                if secret_changed:
                    self._peers.clear()
                    self.peers_changed.emit({})
                bound_port = self._bound_port
            if old_send_socket is not None:
                old_send_socket.close()
            self.status_changed.emit(
                True,
                self.tr("正在接收，端口 %1").replace("%1",
                                                  str(bound_port)))
            return True, ""

        try:
            new_socket = self._create_socket(config.port)
        except OSError as exc:
            message = self.tr("无法监听共享端口 %1：%2")
            return False, message.replace("%1", str(config.port)).replace(
                "%2", str(exc))
        try:
            new_send_socket = self._create_send_socket(config.network_ip)
        except OSError as exc:
            new_socket.close()
            return False, self.tr("无法绑定共享网段 %1：%2").replace(
                "%1", config.network_ip).replace("%2", str(exc))

        self.stop()
        with self._lock:
            self._config = config
            self._cipher = cipher
            self._socket = new_socket
            self._send_socket = new_send_socket
            self._bound_port = new_socket.getsockname()[1]
            self._peers.clear()
            stop_event = threading.Event()
            self._stop_event = stop_event
            worker = threading.Thread(
                target=self._run,
                args=(new_socket, stop_event),
                name="LanSharing",
                daemon=True,
            )
            self._thread = worker
            worker.start()
        self.peers_changed.emit({})
        self.status_changed.emit(
            True,
            self.tr("正在接收，端口 %1").replace("%1", str(self._bound_port)))
        return True, ""

    @staticmethod
    def _create_socket(port: int) -> socket.socket:
        udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            udp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            udp_socket.settimeout(0.2)
            udp_socket.bind(("", port))
            return udp_socket
        except Exception:
            udp_socket.close()
            raise

    @staticmethod
    def _create_send_socket(local_ip: str) -> socket.socket:
        udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            udp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            udp_socket.bind((local_ip or "", 0))
            return udp_socket
        except Exception:
            udp_socket.close()
            raise

    def stop(self):
        with self._lock:
            stop_event = self._stop_event
            udp_socket = self._socket
            send_socket = self._send_socket
            worker = self._thread
            self._stop_event = None
            self._socket = None
            self._send_socket = None
            self._thread = None
            self._bound_port = None
            self._config = None
            self._cipher = None
            self._task_status = None
            self._peers.clear()
        if stop_event is not None:
            stop_event.set()
        if udp_socket is not None:
            udp_socket.close()
        if send_socket is not None:
            send_socket.close()
        if worker is not None and worker is not threading.current_thread():
            worker.join(timeout=2)
        self.peers_changed.emit({})

    def snapshot(self) -> dict[str, dict]:
        with self._lock:
            return {
                node_id: {
                    key: value
                    for key, value in peer.items() if key != "_last_received"
                }
                for node_id, peer in self._peers.items()
            }

    def set_task_status(self, task_id: str, status: Optional[TaskStatus]):
        with self._lock:
            if self._config and self._config.task_status_id == task_id:
                self._task_status = status.value if status is not None else None

    def _collect_data(self, config: SharingConfig) -> dict:
        drives = self._collect_drives(config)
        with self._lock:
            task_status = self._task_status

        return {
            "version": 1,
            "node_id": self._node_id,
            "boot_id": self._boot_id,
            "sequence": self._sequence,
            "name": config.name or platform.node() or "Unknown",
            "sent_at": time.time(),
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": psutil.virtual_memory().percent,
            "drives": drives,
            "task_status": task_status,
        }

    @staticmethod
    def _collect_drives(config: SharingConfig) -> list[dict]:
        drives = []
        seen = set()
        for partition in psutil.disk_partitions(all=False):
            mount = partition.mountpoint.rstrip("\\/")
            if not mount or mount in seen:
                continue
            seen.add(mount)
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except (PermissionError, OSError):
                continue
            drives.append({
                "device": mount,
                "total": int(usage.total),
                "used": int(usage.used),
                "free": int(usage.free),
            })

        if config.drive == "sticky":
            selected = {
                path.rstrip("\\/").casefold()
                for path in config.sticky_drives
            }
            chosen = [
                drive for drive in drives
                if not selected or drive["device"].casefold() in selected
            ]
        else:
            chosen = [
                drive for drive in drives
                if drive["device"].casefold() == config.drive.casefold()
            ]
            if not chosen and drives:
                chosen = [drives[0]]
        if not chosen and drives:
            chosen = [drives[0]]
        return chosen[:16]

    def _run(self, udp_socket: socket.socket, stop_event: threading.Event):
        next_send = 0.0
        while not stop_event.is_set():
            now = time.monotonic()
            with self._lock:
                config = self._config
                cipher = self._cipher
                send_socket = self._send_socket
            if config is None:
                break

            if config.enabled and cipher is not None and now >= next_send:
                try:
                    data = self._collect_data(config)
                    self._sequence += 1
                    payload = cipher.encrypt(
                        json.dumps(data,
                                   ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8"))
                    if len(payload) <= _MAX_DATAGRAM_SIZE:
                        if send_socket is None:
                            raise OSError("LAN sharing sender is unavailable")
                        send_socket.sendto(
                            payload,
                            (config.network_broadcast, self._bound_port))
                    else:
                        _LOG.warning(
                            "Skipping LAN update: encrypted payload exceeds the datagram limit"
                        )
                except (psutil.Error, OSError, ValueError, TypeError) as exc:
                    _LOG.warning("Could not send LAN telemetry: %s", exc)
                next_send = now + 1.0

            try:
                payload, address = udp_socket.recvfrom(_MAX_DATAGRAM_SIZE + 1)
            except socket.timeout:
                self._expire_peers(time.monotonic())
                continue
            except OSError:
                if not stop_event.is_set():
                    _LOG.exception("LAN sharing socket failed")
                    self.status_changed.emit(False, self.tr("共享网络连接中断"))
                break

            if len(payload) > _MAX_DATAGRAM_SIZE:
                continue
            self._accept_payload(payload, address[0])
            self._expire_peers(time.monotonic())

    def _accept_payload(self, payload: bytes, source_ip: str):
        with self._lock:
            cipher = self._cipher
        if cipher is None:
            return
        try:
            data = json.loads(cipher.decrypt(payload).decode("utf-8"))
        except InvalidToken:
            _LOG.debug("Rejected LAN telemetry from %s: invalid password or ciphertext",
                       source_ip)
            return
        except (UnicodeDecodeError, json.JSONDecodeError):
            _LOG.debug("Rejected LAN telemetry from %s: invalid JSON payload",
                       source_ip)
            return
        peer = self._validate_payload(data, source_ip)
        if peer is None:
            _LOG.debug("Rejected LAN telemetry payload from %s", source_ip)
            return
        if peer["node_id"] == self._node_id:
            return

        with self._lock:
            current = self._peers.get(peer["node_id"])
            if current and current.get("boot_id") == peer["boot_id"]:
                if peer["sequence"] <= current.get("sequence", -1):
                    return
            for old_id, old_peer in tuple(self._peers.items()):
                if old_id != peer["node_id"] and old_peer.get(
                        "ip") == peer["ip"]:
                    self._peers.pop(old_id, None)
            if current is None and len(self._peers) >= _MAX_PEERS:
                oldest_id = min(
                    self._peers,
                    key=lambda key: self._peers[key].get("_last_received", 0))
                self._peers.pop(oldest_id, None)
            peer["_last_received"] = time.monotonic()
            self._peers[peer["node_id"]] = peer
            snapshot = self.snapshot()
        self.peers_changed.emit(snapshot)

    @staticmethod
    def _validate_payload(data: Any, source_ip: str) -> Optional[dict]:
        if not isinstance(data, dict) or data.get("version") != 1:
            return None
        node_id_raw = data.get("node_id")
        boot_id_raw = data.get("boot_id")
        name_raw = data.get("name")
        if not (isinstance(node_id_raw, str) and node_id_raw
                and isinstance(boot_id_raw, str) and boot_id_raw
                and isinstance(name_raw, str) and name_raw):
            return None
        node_id: str = node_id_raw
        boot_id: str = boot_id_raw
        name: str = name_raw
        name = "".join(char for char in name if char.isprintable()).strip()
        if not name:
            return None
        sent_at = data.get("sent_at")
        sequence = data.get("sequence")
        if not isinstance(sent_at, (int, float)) or type(sequence) is not int:
            return None
        try:
            sent_at = float(sent_at)
        except (OverflowError, ValueError):
            return None
        if (not math.isfinite(sent_at)
                or abs(time.time() - sent_at) > _MAX_PACKET_CLOCK_SKEW_SECONDS
                or sequence < 0):
            return None

        def percent(key: str) -> float:
            value = data.get(key)
            if not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be numeric")
            try:
                value = float(value)
            except (OverflowError, ValueError) as exc:
                raise ValueError(f"{key} must be finite") from exc
            if not math.isfinite(value):
                raise ValueError(f"{key} must be finite")
            return min(100.0, max(0.0, value))

        drives = []
        raw_drives = data.get("drives", [])
        if not isinstance(raw_drives, list):
            return None
        for drive in raw_drives[:16]:
            if not isinstance(drive, dict):
                continue
            device = drive.get("device")
            total = drive.get("total")
            used = drive.get("used")
            if (not isinstance(device, str) or len(device) > 64
                    or not all(char.isprintable() for char in device)
                    or type(total) is not int or total < 0 or total > 2**63 - 1
                    or type(used) is not int or used < 0 or used > 2**63 - 1):
                continue
            drives.append({
                "device": device,
                "total": total,
                "used": min(total, used),
                "free": max(0, total - used),
            })

        task_status = data.get("task_status")
        if (not isinstance(task_status, str)
                or task_status not in _TASK_STATUS_VALUES):
            task_status = None
        try:
            cpu = percent("cpu_percent")
            memory = percent("memory_percent")
        except ValueError:
            return None
        return {
            "node_id": node_id[:80],
            "boot_id": boot_id[:80],
            "sequence": sequence,
            "name": name[:80],
            "ip": source_ip,
            "sent_at": float(sent_at),
            "cpu_percent": cpu,
            "memory_percent": memory,
            "drives": drives,
            "task_status": task_status,
            "received_at": time.time(),
        }

    def _expire_peers(self, now: float):
        with self._lock:
            expired = [
                node_id for node_id, peer in self._peers.items() if now -
                peer.get("_last_received", now) > _PEER_TIMEOUT_SECONDS
            ]
            for node_id in expired:
                self._peers.pop(node_id, None)
            if expired:
                snapshot = self.snapshot()
            else:
                snapshot = None
        if snapshot is not None:
            self.peers_changed.emit(snapshot)

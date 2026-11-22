import json
import math
import socket
import time
import uuid

from src.network.lan_sharing import _derive_fernet
from src.models.enums import TaskStatus

secret = "123456789012"
cipher = _derive_fernet(secret)
if cipher is None:
    raise ValueError("共享口令不能为空")

duration_seconds = 60
total_bytes = 500 * 1024**3
total_bytes2 = 500 * 1024**3
boot_id = str(uuid.uuid4())
start = time.monotonic()
next_send = start
sequence = 0
task_statuses = list(TaskStatus)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    while time.monotonic() - start < duration_seconds:
        phase = sequence
        cpu_percent = 15 + 70 * (0.5 +
                                 0.5 * math.sin(2 * math.pi * phase / 20))
        memory_percent = 25 + 50 * (
            0.5 + 0.5 * math.sin(2 * math.pi * phase / 35 + 0.8))
        disk_percent = 40 + 55 * (
            0.5 + 0.5 * math.sin(2 * math.pi * phase / 30 + 1.6))
        disk_percent2 = 20 + 55 * (
            0.5 + 0.5 * math.sin(2 * math.pi * phase / 30 + 1.6))
        task_status = task_statuses[sequence % len(task_statuses)]

        payload = {
            "version":
            1,
            "node_id":
            "local-test-sender",
            "boot_id":
            boot_id,
            "sequence":
            sequence,
            "name":
            "本机测试",
            "sent_at":
            time.time(),
            "cpu_percent":
            cpu_percent,
            "memory_percent":
            memory_percent,
            "drives": [{
                "device": "C:",
                "total": total_bytes,
                "used": int(total_bytes * disk_percent / 100),
            }, {
                "device": "D:",
                "total": total_bytes2,
                "used": int(total_bytes2 * disk_percent2 / 100),
            }],
            "task_status":
            task_status.value,
        }
        packet = cipher.encrypt(json.dumps(payload).encode("utf-8"))
        sock.sendto(packet, ("127.0.0.1", 8765))
        print(f"已发送第 {sequence + 1} 次: "
              f"CPU {cpu_percent:.0f}% / 内存 {memory_percent:.0f}% / "
              f"C: {disk_percent:.0f}% / 任务状态 {task_status.display_name()}")

        sequence += 1
        next_send += 1
        time.sleep(max(0, next_send - time.monotonic()))

print("本机模拟数据发送完成。")

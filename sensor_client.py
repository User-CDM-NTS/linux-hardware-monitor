"""Nonblocking readers for optional local sensor streams. No requests are sent."""
import socket
import json


def temperatures(line):
    gpu, = json.loads(line)["gpus"]
    if gpu["index"] != 0:
        raise ValueError
    return tuple(v if type(v) is int and -50 <= v <= 200 else None
                 for v in (gpu.get("junction"), gpu.get("vram")))


def watts(line):
    value = float(line)
    if not 0 <= value <= 5000:
        raise ValueError
    return (value,)


class Sensor:
    def __init__(self, name):
        self.path = "/run/lhm-" + name + ".sock"
        self.decode, self.empty = (temperatures, (None, None)) if name == "gpu" else (watts, (None,))
        self.sock = None
        self.retry = 0
        self.value = self.empty
        self.pending = b""

    def close(self):
        if self.sock is not None:
            self.sock.close()
        self.sock = None
        self.value = self.empty
        self.pending = b""

    def poll(self, now):
        if self.sock is None and now < self.retry:
            return self.empty, False
        try:
            if self.sock is None:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.setblocking(False)
                self.sock.connect(self.path)
                self.last = now
            try:
                data = self.sock.recv(65536)
            except BlockingIOError:
                data = None
            if data == b"" or now - self.last > 4:
                raise ConnectionError
            if data:
                *lines, self.pending = (self.pending + data).split(b"\n")
                if len(self.pending) > 8192:
                    raise ValueError
                if lines:
                    self.value = self.decode(lines[-1])
                    self.last = now
                    return self.value, True
            return (self.value if now - self.last <= 2.5 else self.empty), False
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            self.close()
            self.retry = now + 10
            return self.empty, False

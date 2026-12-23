import unittest
import socket
import tempfile
from sensor_client import Sensor
from hardware_monitor_dev import Statistics


class Tests(unittest.TestCase):
    def test_rolling(self):
        stats = Statistics(1800)
        for t in range(2701):
            stats.add(t, t)
        self.assertEqual((stats.minimum, stats.maximum, stats.average), (900,2700,1800))
        stats.add(None,4501)
        self.assertEqual((stats.minimum, stats.maximum, stats.average), (None,)*3)

    def test_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, msg, expected in [
                ("gpu", b'{"gpus":[{"index":0,"junction":79,"vram":76}]}', (79,76)),
                ("cpu", b'45.1', (45.1,))]:
                c = Sensor(name)
                self.addCleanup(c.close)
                c.path = tmp + "/" + name
                self.assertEqual(c.poll(0), (c.empty,False))
                with socket.socket(socket.AF_UNIX) as listener:
                    listener.bind(c.path)
                    listener.listen()
                    listener.settimeout(1)
                    c.poll(11)
                    with listener.accept()[0] as peer:
                        peer.sendall(msg)
                        self.assertFalse(c.poll(12)[1])
                        peer.sendall(b'\n')
                        self.assertEqual(c.poll(13), (expected,True))
                        self.assertEqual(c.poll(14), (expected,False))
                        self.assertEqual(c.poll(16), (c.empty,False))
                    self.assertEqual(c.poll(17), (c.empty,False))
                    c.poll(28)
                    with listener.accept()[0] as peer:
                        peer.sendall(b'invalid\n')
                        self.assertEqual(c.poll(29), (c.empty,False))

    def test_connected(self):
        for name, raw, values in [
            ('gpu', b'{"gpus":[{"index":0,"junction":79,"vram":76}]}', (79,76)),
            ('cpu', b'45.1', (45.1,))]:
            c = Sensor(name)
            c.sock, peer = socket.socketpair()
            c.sock.setblocking(False)
            c.last = 0
            with peer, c.sock:
                peer.sendall(raw)
                self.assertFalse(c.poll(1)[1])
                peer.sendall(b'\n')
                self.assertEqual(c.poll(2), (values, True))
                self.assertEqual(c.poll(3), (values, False))
                self.assertEqual(c.poll(5), (c.empty, False))
                peer.shutdown(socket.SHUT_WR)
                self.assertEqual(c.poll(5.1), (c.empty, False))
                self.assertIsNone(c.sock)

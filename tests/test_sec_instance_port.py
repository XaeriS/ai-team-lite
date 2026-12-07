import socket
import threading
import time

from app import main


class FakeBridge:
    def __init__(self):
        self.shown = threading.Event()

    def show(self):
        self.shown.set()


def test_idle_client_does_not_block_show_window():
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    lock.bind(("127.0.0.1", 0))
    lock.listen(5)
    port = lock.getsockname()[1]
    bridge = FakeBridge()
    threading.Thread(target=main.instance_listener, args=(lock, bridge), daemon=True).start()
    idle = socket.create_connection(("127.0.0.1", port))   # connects, sends nothing
    try:
        time.sleep(0.2)
        with socket.create_connection(("127.0.0.1", port), timeout=6) as c:
            c.sendall(b"show")
            assert c.recv(8) == b"ok"
        assert bridge.shown.wait(1)
    finally:
        idle.close()
        lock.close()

import threading
import time

from SocketTCP import SocketTCP


def test_transfer(mode: str = "go_back_n") -> None:
    received: dict[str, bytes] = {}

    def server() -> None:
        sock = SocketTCP()
        sock.bind(("127.0.0.1", 15000))
        conn, _ = sock.accept()
        data = b""
        while conn.bytes_remaining > 0 or not data:
            chunk = conn.recv(1024, mode=mode)
            if chunk:
                data += chunk
            if conn.bytes_remaining == 0 and data:
                break
        received["data"] = data
        conn.recv_close()

    thread = threading.Thread(target=server, daemon=True)
    thread.start()
    time.sleep(0.3)

    client = SocketTCP()
    client.connect(("127.0.0.1", 15000))
    message = b"hello go back n with congestion control"
    client.send(message, mode=mode)
    client.close()
    thread.join(timeout=15)

    assert received.get("data") == message, received
    print(f"transfer ok ({mode})")


if __name__ == "__main__":
    test_transfer("stop_and_wait")
    test_transfer("go_back_n")

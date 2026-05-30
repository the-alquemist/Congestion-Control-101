import argparse
import time

from SocketTCP import SocketTCP


def run_server(host: str, port: int, mode: str, outfile: str) -> None:
    server = SocketTCP()
    server.bind((host, port))
    print(f"Servidor escuchando en {host}:{port} (mode={mode})")
    conn, addr = server.accept()
    print(f"Conexión desde {addr}")

    expected_size = None
    data = b""
    start = time.time()
    while True:
        chunk = conn.recv(65536, mode=mode)
        if not chunk:
            break
        data += chunk
        if expected_size is None and conn.bytes_remaining == 0 and conn.message_length > 0:
            expected_size = conn.message_length
        if conn.bytes_remaining == 0 and len(data) >= (expected_size or len(data)):
            break

    elapsed = time.time() - start
    with open(outfile, "wb") as f:
        f.write(data)
    print(f"Recibidos {len(data)} bytes en {elapsed:.2f}s")
    conn.recv_close()


def run_client(
    host: str, port: int, mode: str, infile: str, loss: int, debug: bool
) -> None:
    client = SocketTCP()
    client.set_loss_probability(loss)
    if debug:
        client.set_debug_on()
    client.connect((host, port))
    with open(infile, "rb") as f:
        message = f.read()
    start = time.time()
    sent = client.send(message, mode=mode)
    elapsed = time.time() - start
    print(
        f"Enviados {sent} bytes en {elapsed:.2f}s "
        f"({client.number_of_sent_segments} segmentos, mode={mode})"
    )
    client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Cliente/servidor TCP simplificado sobre UDP")
    parser.add_argument("role", choices=["client", "server"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--mode", default="stop_and_wait", choices=["stop_and_wait", "go_back_n"])
    parser.add_argument("--file", required=True)
    parser.add_argument("--loss", type=int, default=0)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    if args.role == "server":
        run_server(args.host, args.port, args.mode, args.file)
    else:
        run_client(args.host, args.port, args.mode, args.file, args.loss, args.debug)


if __name__ == "__main__":
    main()

# TCP-like socket over UDP — Actividad 3 (Stop & Wait) + T2 (Go-Back-N + CC)

import math
import random
import socket
import time

import CongestionControl as cc
import slidingWindowCC as swcc
import timerList as tm


class SocketTCP:
    def __init__(self) -> None:
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.local_address: str | None = None
        self.local_port: int | None = None
        self.remote_address: str | None = None
        self.remote_port: int | None = None
        self.sequence_number = 0
        self.last_peer_seq = 0
        self.state = "closed"
        self.buffer = b""
        self.bytes_remaining = 0
        self.message_length = 0
        self.timeout: float | None = None

        self.window_size = 1
        self.number_of_sent_segments = 0
        self.loss_probability = 0
        self.DEBUG = False
        self.congestion_controler = cc.CongestionControl(8)
        self.congestion_controler.DEBUG = False
        self._handshake_syn_ack_seq: int | None = None
        self._handshake_final_ack_seq: int | None = None

    def bind(self, address: tuple[str, int]) -> None:
        host, port = address
        self.socket.bind((host, port))
        self.local_address = host
        self.local_port = port
        self.state = "listening"

    def connect(self, address: tuple[str, int]) -> None:
        host, port = address
        self.remote_address = host
        self.remote_port = port
        self.sequence_number = random.randint(0, 100)

        syn_header = {"SYN": 1, "ACK": 0, "FIN": 0, "seq": self.sequence_number}
        syn_seg = self.create_segment(syn_header)
        self.socket.sendto(syn_seg, (host, port))

        while True:
            data, (addr, pr) = self.socket.recvfrom(4096)
            try:
                header, _ = self.parse_segment(data)
            except Exception:
                self.socket.sendto(syn_seg, (host, port))
                continue

            if header.get("SYN") == 1 and header.get("ACK") == 1:
                expected_server_seq = self.sequence_number + 1
                if header.get("seq") != expected_server_seq:
                    self.socket.sendto(syn_seg, (host, port))
                    continue

                self.last_peer_seq = expected_server_seq
                self.sequence_number = expected_server_seq + 1
                self._handshake_syn_ack_seq = expected_server_seq
                self._handshake_final_ack_seq = self.sequence_number
                ack_header = {"SYN": 0, "ACK": 1, "FIN": 0, "seq": self.sequence_number}
                ack_seg = self.create_segment(ack_header)
                self.socket.sendto(ack_seg, (addr, pr))
                self.remote_address = addr
                self.remote_port = pr
                self.state = "connected"
                return

            self.socket.sendto(syn_seg, (host, port))

    def accept(self) -> tuple["SocketTCP", tuple[str, int]]:
        if self.state != "listening":
            raise RuntimeError("Socket is not listening")

        while True:
            data, (client_addr, client_port) = self.socket.recvfrom(4096)
            try:
                header, _ = self.parse_segment(data)
            except Exception:
                continue
            if header.get("SYN") == 1 and header.get("ACK") == 0:
                client_isn = header.get("seq")
                break

        new_sock = SocketTCP()
        bind_host = self.local_address if self.local_address is not None else ""
        new_sock.socket.bind((bind_host, 0))
        new_host, new_port = new_sock.socket.getsockname()
        new_sock.local_address = new_host
        new_sock.local_port = new_port
        new_sock.remote_address = client_addr
        new_sock.remote_port = client_port
        new_sock.sequence_number = client_isn + 1
        new_sock.last_peer_seq = client_isn
        new_sock._handshake_syn_ack_seq = client_isn + 1
        new_sock._handshake_final_ack_seq = client_isn + 2

        synack_header = {"SYN": 1, "ACK": 1, "FIN": 0, "seq": new_sock.sequence_number}
        synack_seg = new_sock.create_segment(synack_header)
        new_sock.socket.sendto(synack_seg, (client_addr, client_port))

        while True:
            data, (addr, pr) = new_sock.socket.recvfrom(4096)
            try:
                header, _ = new_sock.parse_segment(data)
            except Exception:
                new_sock.socket.sendto(synack_seg, (client_addr, client_port))
                continue
            if header.get("ACK") == 1 and header.get("seq") == client_isn + 2:
                new_sock.remote_address = addr
                new_sock.remote_port = pr
                new_sock.last_peer_seq = header.get("seq")
                new_sock.sequence_number = header.get("seq")
                new_sock.state = "connected"
                return new_sock, (new_host, new_port)
            new_sock.socket.sendto(synack_seg, (client_addr, client_port))

    def send(self, message: bytes | str, mode: str = "stop_and_wait") -> int | None:
        if mode == "stop_and_wait":
            return self.send_using_stop_and_wait(message)
        if mode == "go_back_n":
            return self.send_using_go_back_n(message)
        raise ValueError(f"Unknown send mode: {mode}")

    def recv(self, buffer_size: int = 1024, mode: str = "stop_and_wait") -> bytes:
        if mode == "stop_and_wait":
            return self.recv_using_stop_and_wait(buffer_size)
        if mode == "go_back_n":
            return self.recv_using_go_back_n(buffer_size)
        raise ValueError(f"Unknown recv mode: {mode}")

    def _message_bytes(self, message: bytes | str) -> bytes:
        if isinstance(message, bytes):
            return message
        if isinstance(message, str):
            return message.encode("utf-8")
        try:
            return bytes(message)
        except Exception as exc:
            raise TypeError("message must be str or bytes-like") from exc

    def send_using_stop_and_wait(self, message: bytes | str) -> int:
        if self.state != "connected":
            raise RuntimeError("Socket is not connected")

        message_bytes = self._message_bytes(message)
        chunk_size = 16
        timeout_seconds = 1.0
        length_payload = str(len(message_bytes)).encode("utf-8")
        segments = [length_payload]
        for i in range(0, len(message_bytes), chunk_size):
            segments.append(message_bytes[i : i + chunk_size])

        previous_timeout = self.socket.gettimeout()
        self.socket.settimeout(timeout_seconds)
        try:
            for segment_index, payload in enumerate(segments):
                segment = self._create_data_segment(self.sequence_number, payload)
                expected_ack_seq = self.sequence_number + len(payload)
                is_last_segment = segment_index == len(segments) - 1
                last_segment_timeout_count = 0

                while True:
                    self.send_con_perdidas(segment, (self.remote_address, self.remote_port))
                    try:
                        ack_data, (ack_addr, ack_port) = self.socket.recvfrom(4096)
                    except socket.timeout:
                        if is_last_segment:
                            last_segment_timeout_count += 1
                            if last_segment_timeout_count >= 6:
                                self.sequence_number = expected_ack_seq
                                self.last_peer_seq = expected_ack_seq
                                break
                        continue

                    if ack_addr != self.remote_address or ack_port != self.remote_port:
                        continue

                    try:
                        ack_header, _ = self.parse_segment(ack_data)
                    except Exception:
                        continue

                    if (
                        ack_header.get("SYN") == 0
                        and ack_header.get("ACK") == 1
                        and ack_header.get("seq") == expected_ack_seq
                    ):
                        self.last_peer_seq = ack_header.get("seq")
                        self.sequence_number = expected_ack_seq
                        break
                    if self._is_stale_syn_ack(ack_header):
                        self._resend_handshake_final_ack()
                        continue
        finally:
            self.socket.settimeout(previous_timeout)

        return len(message_bytes)

    def recv_using_stop_and_wait(self, buffer_size: int = 1024) -> bytes:
        if self.state != "connected":
            raise RuntimeError("Socket is not connected")
        if buffer_size <= 0:
            raise ValueError("buffer_size must be greater than 0")

        def send_ack(seq_value: int) -> None:
            ack_header = {"SYN": 0, "ACK": 1, "FIN": 0, "seq": seq_value}
            ack_segment = self.create_segment(ack_header)
            self.send_con_perdidas(ack_segment, (self.remote_address, self.remote_port))

        if self.bytes_remaining == 0 and not self.buffer:
            while True:
                data, (address, port) = self.socket.recvfrom(4096)
                try:
                    header, payload = self.parse_segment(data)
                except Exception:
                    continue

                self.remote_address = address
                self.remote_port = port

                if self._is_stale_syn_ack(header):
                    self._resend_handshake_final_ack()
                    continue

                if header.get("SYN") == 1 and header.get("ACK") == 0 and header.get("seq") == self.last_peer_seq:
                    try:
                        self.message_length = int(payload.decode("utf-8"))
                    except Exception:
                        self.message_length = 0
                    self.bytes_remaining = self.message_length
                    send_ack(header.get("seq") + len(payload))
                    self.last_peer_seq = header.get("seq") + len(payload)
                    break
                if header.get("SYN") == 1 and header.get("ACK") == 0 and header.get("seq") < self.last_peer_seq:
                    send_ack(header.get("seq") + len(payload))

        target_size = min(buffer_size, self.bytes_remaining)
        while len(self.buffer) < target_size and self.bytes_remaining > 0:
            data, (address, port) = self.socket.recvfrom(4096)
            try:
                header, payload = self.parse_segment(data)
            except Exception:
                continue

            self.remote_address = address
            self.remote_port = port

            if header.get("SYN") == 1 and header.get("ACK") == 0 and header.get("seq") == self.last_peer_seq:
                self.buffer += payload
                send_ack(header.get("seq") + len(payload))
                self.last_peer_seq = header.get("seq") + len(payload)
            elif header.get("SYN") == 1 and header.get("ACK") == 0 and header.get("seq") < self.last_peer_seq:
                send_ack(header.get("seq") + len(payload))

        bytes_to_return = min(buffer_size, self.bytes_remaining, len(self.buffer))
        result = self.buffer[:bytes_to_return]
        self.buffer = self.buffer[bytes_to_return:]
        self.bytes_remaining -= bytes_to_return
        return result

    def send_using_go_back_n(self, message: bytes | str) -> int:
        if self.state != "connected":
            raise RuntimeError("Socket is not connected")

        message_bytes = self._message_bytes(message)
        mss = self.congestion_controler.MSS
        length_payload = str(len(message_bytes)).encode("utf-8")
        data_list = [length_payload] + self._split_message(message_bytes, mss)

        initial_seq = self.sequence_number
        self.window_size = self.congestion_controler.get_MSS_in_cwnd()
        sender_window = swcc.SlidingWindowCC(self.window_size, data_list, initial_seq)

        if self.DEBUG:
            print(f"[CC debug] cwnd={self.congestion_controler.get_cwnd()} bytes")
            print(f"[CC debug] window_size={self.window_size} segments")
            print(sender_window)

        timeout_seconds = 1.0
        timer_list = tm.TimerList(int(timeout_seconds), 1)
        timer_index = 0

        self._send_gbn_window(sender_window, timer_list, timer_index)
        previous_timeout = self.socket.gettimeout()
        self.socket.setblocking(False)

        try:
            while True:
                try:
                    timed_out = timer_list.get_timed_out_timers()
                    if timed_out:
                        timer_list.stop_timer(timer_index)
                        self._send_gbn_window(sender_window, timer_list, timer_index)
                        self.congestion_controler.event_timeout()
                        self._update_cc_window(sender_window)
                        if self.DEBUG:
                            self._print_cc_state("timeout", sender_window)

                    ack_data, (ack_addr, ack_port) = self.socket.recvfrom(4096)
                except BlockingIOError:
                    continue

                if ack_addr != self.remote_address or ack_port != self.remote_port:
                    continue

                try:
                    ack_header, _ = self.parse_segment(ack_data)
                except Exception:
                    continue

                if self._is_stale_syn_ack(ack_header):
                    self._resend_handshake_final_ack()
                    continue

                steps = self._resolve_gbn_ack_steps(sender_window, ack_header.get("seq"))
                if steps <= 0:
                    continue

                timer_list.stop_timer(timer_index)
                last_index = self.window_size - 1
                for step in range(1, steps + 1):
                    sender_window.move_window(1)
                    payload = sender_window.get_data(last_index)
                    if payload is not None:
                        seq = sender_window.get_sequence_number(last_index)
                        segment = self._create_data_segment(seq, payload)
                        self.send_con_perdidas(segment, (self.remote_address, self.remote_port))
                        if step == 1:
                            timer_list.start_timer(timer_index)
                    else:
                        timer_list.start_timer(timer_index)

                self.congestion_controler.event_ack_received()
                self._update_cc_window(sender_window)
                if self.DEBUG:
                    self._print_cc_state("ack", sender_window)

                if sender_window.get_data(0) is None:
                    self.sequence_number = ack_header.get("seq")
                    self.last_peer_seq = ack_header.get("seq")
                    return len(message_bytes)
        finally:
            self.socket.setblocking(True)
            self.socket.settimeout(previous_timeout)

    def recv_using_go_back_n(self, buffer_size: int = 1024) -> bytes:
        return self.recv_using_stop_and_wait(buffer_size)

    def _send_gbn_window(
        self,
        sender_window: swcc.SlidingWindowCC,
        timer_list: tm.TimerList,
        timer_index: int,
    ) -> None:
        address = (self.remote_address, self.remote_port)
        for wnd_index in range(self.window_size):
            payload = sender_window.get_data(wnd_index)
            if payload is None:
                timer_list.start_timer(timer_index)
                return
            seq = sender_window.get_sequence_number(wnd_index)
            segment = self._create_data_segment(seq, payload)
            self.send_con_perdidas(segment, address)
            if wnd_index == 0:
                timer_list.start_timer(timer_index)

    def _update_cc_window(self, sender_window: swcc.SlidingWindowCC) -> None:
        self.window_size = self.congestion_controler.get_MSS_in_cwnd()
        sender_window.update_window_size(self.window_size)

    def _resolve_gbn_ack_steps(
        self, sender_window: swcc.SlidingWindowCC, ack_seq: int
    ) -> int:
        while True:
            steps = self._steps_to_move_gbn(sender_window, ack_seq)
            if steps > 0:
                return steps
            if ack_seq <= self._max_ack_seq_in_window(sender_window):
                return -1
            sender_window.move_window(1)

    def _steps_to_move_gbn(self, sender_window: swcc.SlidingWindowCC, ack_seq: int) -> int:
        for i in range(sender_window.window_size):
            seq = sender_window.get_sequence_number(i)
            payload = sender_window.get_data(i)
            if seq is None or payload is None:
                continue
            if seq + len(payload) == ack_seq:
                return i + 1
        return -1

    def _max_ack_seq_in_window(self, sender_window: swcc.SlidingWindowCC) -> int:
        max_end = -1
        for i in range(sender_window.window_size):
            seq = sender_window.get_sequence_number(i)
            payload = sender_window.get_data(i)
            if seq is not None and payload is not None:
                max_end = max(max_end, seq + len(payload))
        return max_end

    def _split_message(self, message_bytes: bytes, chunk_size: int) -> list[bytes]:
        if not message_bytes:
            return []
        n_chunks = math.ceil(len(message_bytes) / chunk_size)
        return [
            message_bytes[i * chunk_size : (i + 1) * chunk_size] for i in range(n_chunks)
        ]

    def _create_data_segment(self, seq: int, payload: bytes) -> bytes:
        header = {"SYN": 1, "ACK": 0, "FIN": 0, "seq": seq}
        return self.create_segment(header, payload)

    def _is_stale_syn_ack(self, header: dict[str, int]) -> bool:
        return (
            self._handshake_syn_ack_seq is not None
            and header.get("SYN") == 1
            and header.get("ACK") == 1
            and header.get("seq") == self._handshake_syn_ack_seq
        )

    def _resend_handshake_final_ack(self) -> None:
        if self._handshake_final_ack_seq is None:
            return
        ack_header = {"SYN": 0, "ACK": 1, "FIN": 0, "seq": self._handshake_final_ack_seq}
        ack_seg = self.create_segment(ack_header)
        self.send_con_perdidas(ack_seg, (self.remote_address, self.remote_port))

    def _print_cc_state(self, event: str, sender_window: swcc.SlidingWindowCC) -> None:
        print(
            f"[CC debug] {event} -> cwnd={self.congestion_controler.get_cwnd()} "
            f"state={self.congestion_controler.current_state} "
            f"ssthresh={self.congestion_controler.get_ssthresh()}"
        )
        print(sender_window)

    def set_loss_probability(self, loss_probability: int) -> None:
        self.loss_probability = loss_probability

    def set_debug_on(self) -> None:
        self.DEBUG = True
        self.congestion_controler.DEBUG = True

    def set_debug_off(self) -> None:
        self.DEBUG = False
        self.congestion_controler.DEBUG = False

    def send_con_perdidas(self, segment: bytes, address: tuple[str, int]) -> None:
        if random.randint(0, 100) >= self.loss_probability:
            self.socket.sendto(segment, address)
            self.number_of_sent_segments += 1
            if self.DEBUG:
                print(f"Se envió: {segment}")
        elif self.DEBUG:
            print(f"Oh no, se perdió: {segment}")

    def close(self) -> None:
        if self.state != "connected":
            if self.socket:
                self.socket.close()
            self.state = "closed"
            return

        timeout_seconds = 1.0
        previous_timeout = self.socket.gettimeout()
        self.socket.settimeout(timeout_seconds)
        try:
            fin_seq = self.sequence_number
            fin_header = {"SYN": 0, "ACK": 0, "FIN": 1, "seq": fin_seq}
            fin_segment = self.create_segment(fin_header)
            timeout_count = 0

            while timeout_count < 3:
                self.socket.sendto(fin_segment, (self.remote_address, self.remote_port))
                try:
                    response_data, (response_addr, response_port) = self.socket.recvfrom(4096)
                except socket.timeout:
                    timeout_count += 1
                    continue

                if response_addr != self.remote_address or response_port != self.remote_port:
                    continue

                try:
                    response_header, _ = self.parse_segment(response_data)
                except Exception:
                    continue

                if (
                    response_header.get("FIN") == 1
                    and response_header.get("ACK") == 1
                    and response_header.get("seq") == fin_seq + 1
                ):
                    self.last_peer_seq = response_header.get("seq")
                    self.sequence_number = fin_seq + 1
                    break

            if timeout_count >= 3:
                self.socket.close()
                self.state = "closed"
                return

            final_ack_seq = self.sequence_number + 1
            final_ack_header = {"SYN": 0, "ACK": 1, "FIN": 0, "seq": final_ack_seq}
            final_ack_segment = self.create_segment(final_ack_header)
            for ack_index in range(3):
                self.socket.sendto(final_ack_segment, (self.remote_address, self.remote_port))
                self.last_peer_seq = final_ack_seq
                self.sequence_number = final_ack_seq
                if ack_index < 2:
                    time.sleep(timeout_seconds)
        finally:
            try:
                self.socket.settimeout(previous_timeout)
            except OSError:
                pass

        self.socket.close()
        self.state = "closed"

    def recv_close(self) -> None:
        if self.state != "connected":
            raise RuntimeError("Socket is not connected")

        timeout_seconds = 1.0
        previous_timeout = self.socket.gettimeout()
        self.socket.settimeout(timeout_seconds)
        try:
            while True:
                try:
                    fin_data, (fin_addr, fin_port) = self.socket.recvfrom(4096)
                except socket.timeout:
                    continue

                if fin_addr != self.remote_address or fin_port != self.remote_port:
                    continue

                try:
                    fin_header, _ = self.parse_segment(fin_data)
                except Exception:
                    continue

                if fin_header.get("FIN") == 1 and fin_header.get("ACK") == 0:
                    client_fin_seq = fin_header.get("seq")
                    self.last_peer_seq = client_fin_seq
                    fin_ack_header = {"SYN": 0, "ACK": 1, "FIN": 1, "seq": client_fin_seq + 1}
                    fin_ack_segment = self.create_segment(fin_ack_header)
                    self.socket.sendto(fin_ack_segment, (self.remote_address, self.remote_port))
                    self.sequence_number = client_fin_seq + 1

                    timeout_count = 0
                    while True:
                        try:
                            ack_data, (ack_addr, ack_port) = self.socket.recvfrom(4096)
                        except socket.timeout:
                            timeout_count += 1
                            if timeout_count >= 3:
                                break
                            continue

                        if ack_addr != self.remote_address or ack_port != self.remote_port:
                            continue

                        try:
                            ack_header, _ = self.parse_segment(ack_data)
                        except Exception:
                            continue

                        if (
                            ack_header.get("ACK") == 1
                            and ack_header.get("FIN") == 0
                            and ack_header.get("seq") == client_fin_seq + 2
                        ):
                            self.last_peer_seq = ack_header.get("seq")
                            self.sequence_number = client_fin_seq + 2
                            break
                    break
        finally:
            self.socket.settimeout(previous_timeout)

        self.socket.close()
        self.state = "closed"

    @staticmethod
    def create_segment(header: dict[str, int], payload: bytes = b"") -> bytes:
        sep = "|||"
        syn = "1" if header.get("SYN") else "0"
        ack = "1" if header.get("ACK") else "0"
        fin = "1" if header.get("FIN") else "0"
        seq = str(int(header.get("seq", 0)))
        header_bytes = sep.join([syn, ack, fin, seq, ""]).encode("utf-8")
        return header_bytes + (payload if payload is not None else b"")

    @staticmethod
    def parse_segment(segment: bytes) -> tuple[dict[str, int], bytes]:
        if segment is None:
            raise TypeError("segment must be bytes")
        parts = segment.split(b"|||", 4)
        if len(parts) < 4:
            raise ValueError("segment does not contain a complete header")

        header = {
            "SYN": 1 if parts[0].decode("utf-8") == "1" else 0,
            "ACK": 1 if parts[1].decode("utf-8") == "1" else 0,
            "FIN": 1 if parts[2].decode("utf-8") == "1" else 0,
            "seq": int(parts[3].decode("utf-8") or "0"),
        }
        payload = parts[4] if len(parts) > 4 else b""
        return header, payload

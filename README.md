# Actividad T2 — TCP simplificado con Go-Back-N y control de congestión - CC4303

Educational implementation of a TCP-like socket on top of UDP featuring Stop & Wait, Go-Back-N, and TCP Tahoe-style congestion control (slow start and congestion avoidance). Segments use the format `SYN|||ACK|||FIN|||seq|||payload`.

## Main files

| File | Description |
| --- | --- |
| `SocketTCP.py` | Handshake, connection close, `send`/`recv` with `mode`, Go-Back-N and congestion control. |
| `CongestionControl.py` | Models `cwnd`, `ssthresh`, slow start and AIMD behavior. |
| `slidingWindowCC.py` | Sliding window implementation where sequence numbers are based on bytes sent. |
| `socketUDP.py` | UDP wrapper with multiple timers (from the previous assignment). |
| `timerList.py` | Timer utilities used by Go-Back-N in `SocketTCP`. |
| `ejemplo_de_uso_sliding_windowCC.py` | Example demonstrating `move_window`, `update_window_size` and `put_data`. |
| `CongestionControl_test.py` | Unit tests for `CongestionControl` (course material). |
| `test_transfer.py` | Local transfer test for Stop & Wait and Go-Back-N. |
| `tcp_app.py` | Simple client/server app for file transfer. |
| `informe_t2.md` | Report and answers for the assignment. |

## Compliance with `t2.md`

| Requirement | Status |
| --- | --- |
| `CongestionControl` class with the specified API | Implemented in `CongestionControl.py` |
| `CongestionControl_test.py` with different MSS values | Run using `python3 CongestionControl_test.py` |
| `send_using_stop_and_wait` / `recv_using_stop_and_wait` | Implemented in `SocketTCP.py` |
| `send` / `recv` with `mode` (`stop_and_wait`, `go_back_n`) | Implemented in `SocketTCP.py` |
| `send_using_go_back_n` using `SlidingWindowCC` and MSS=8 | Implemented in `SocketTCP.py` |
| `congestion_controler`, `event_ack_received`, `event_timeout`, `update_window_size` handlers | Implemented inside `send_using_go_back_n` |
| Initial `window_size` = `get_MSS_in_cwnd()` (i.e. 1 at start) | Yes — `cwnd = 1 MSS` initially |
| Debug mode (`set_debug_on`, `_print_cc_state`) | Available |

The sender's Go-Back-N uses `slidingWindowCC` and `timerList`. `socketUDP.py` contains the UDP utilities from the prior assignment; the sliding-window example is in `ejemplo_de_uso_sliding_windowCC.py`.

## Congestion control (`CongestionControl.py`)

```python
CongestionControl(MSS: int)
```

| Function | Description |
| --- | --- |
| `get_cwnd()` | Congestion window size in bytes. |
| `get_MSS_in_cwnd()` | Number of full MSS units that fit in `cwnd` (window size in segments). |
| `event_ack_received()` | Increases `cwnd` (slow start: +1 MSS; AIMD: +MSS/cwnd). |
| `event_timeout()` | Sets `ssthresh = cwnd // 2`, `cwnd = 1 MSS`, and returns to slow start. |
| `is_state_slow_start()` | Returns `True` if in slow start. |
| `is_state_congestion_avoidance()` | Returns `True` if in congestion avoidance. |
| `get_ssthresh()` | Returns the slow-start threshold (`None` until the first timeout). |

For Go-Back-N the controller is typically created as `congestion_controler = CongestionControl(8)`, messages are split into 8-byte chunks, and `window_size = get_MSS_in_cwnd()` (initially **1**).

## Sliding window (`slidingWindowCC.py`)

| Function | Description |
| --- | --- |
| `__init__(window_size, data_list, initial_seq)` | Creates the window and computes sequence numbers by byte length. |
| `move_window(steps_to_move)` | Advances the window. |
| `update_window_size(new_window_size)` | Adjusts the window size (grow or shrink). |
| `get_sequence_number(window_index)` | Returns the sequence number at a window cell. |
| `get_data(window_index)` | Returns the payload at a window cell. |
| `put_data(data, seq, window_index)` | Inserts data into a window cell. |

Interactive example:

```bash
python3 ejemplo_de_uso_sliding_windowCC.py
```

## UDP socket with timers (`socketUDP.py`)

| Function | Description |
| --- | --- |
| `bind(address)` | Binds the UDP socket. |
| `settimeout(timeout)` | Sets the timeout for each timer. |
| `set_timer_list_length(n)` | Number of simultaneous timers. |
| `sendto(data, address, timer_index=0)` | Sends data and starts the specified timer. |
| `recvfrom(buffer_size)` | Receives data or raises `TimeoutError` indicating which timer expired. |
| `stop_timer(timer_index)` | Stops and resets a timer. |
| `get_stopped_timers()` | Returns indices of timers that have already expired. |
| `close()` | Closes the socket. |

## TCP-like socket (`SocketTCP.py`)

Send/receive modes:

```python
sock.send(data, mode="stop_and_wait")   # default
sock.recv(1024, mode="stop_and_wait")

sock.send(data, mode="go_back_n")
sock.recv(1024, mode="go_back_n")
```

| Function | Description |
| --- | --- |
| `send_using_stop_and_wait(message)` | Sends a single in-flight segment; chunks are 16 bytes. |
| `recv_using_stop_and_wait(buffer_size)` | Ordered receive with one ACK per segment. |
| `send_using_go_back_n(message)` | Go-Back-N sender integrated with `CongestionControl` and `SlidingWindowCC`. |
| `recv_using_go_back_n(buffer_size)` | Compatible receiver (cumulative in-order ACKs). |
| `_send_gbn_window(...)` | Sends/retransmits the current window. |
| `_update_cc_window(sender_window)` | Synchronizes `window_size` with `cwnd`. |
| `_resolve_gbn_ack_steps(...)` | Advances the window based on ACKs; handles edge cases when window shrinks. |
| `set_loss_probability(p)` | Simulated loss probability on the sender (0–100). |
| `set_debug_on()` / `set_debug_off()` | Enable/disable tracing of segments and congestion state. |

## How to run the tests

Use `python3` for all commands.

### 1. Congestion control (Part 1 of `t2.md`)

```bash
python3 CongestionControl_test.py
```

It should print five `passed` lines for each MSS value (4, 7, 8, 16): initialization, ACKs during slow start, timeout, transition to AIMD, and timeout during avoidance.

Manual test with a different MSS:

```python
from CongestionControl_test import congestion_control_object_test
congestion_control_object_test(MSS=7)
```

### 2. Sliding window example (course demo)

```bash
python3 ejemplo_de_uso_sliding_windowCC.py
```

### 3. Local transfer

```bash
python3 test_transfer.py
```

Expected output: `transfer ok (stop_and_wait)` and `transfer ok (go_back_n)`.

### 4. File transfer with `tcp_app.py`

Terminal 1 (server):

```bash
python3 tcp_app.py server --host 127.0.0.1 --port 8000 --mode go_back_n --file recibido.bin
```

Terminal 2 (client):

```bash
python3 tcp_app.py client --host 127.0.0.1 --port 8000 --mode go_back_n --file archivo.bin
```

With simulated 20% loss and congestion debug enabled:

```bash
python3 tcp_app.py client --host 127.0.0.1 --port 8000 --mode go_back_n --file archivo.bin --loss 20 --debug
```

Stop & Wait (previous assignment):

```bash
python3 tcp_app.py server --mode stop_and_wait --file recibido.bin
python3 tcp_app.py client --mode stop_and_wait --file archivo.bin
```

### 5. Quick syntax check

```bash
python3 -m py_compile SocketTCP.py CongestionControl.py slidingWindowCC.py socketUDP.py timerList.py
```

## Verified results

| Test | Result |
| --- | --- |
| `python3 CongestionControl_test.py` | Passes for MSS 4, 7, 8 and 16 |
| `python3 ejemplo_de_uso_sliding_windowCC.py` | Runs without errors |
| `python3 test_transfer.py` | `transfer ok` in both modes |
| `tcp_app.py` Go-Back-N without loss | Successful end-to-end transfer |

## Limitations

- Fast recovery is not implemented (this is a simplified TCP Tahoe). 
- Loss is simulated at the sender via `set_loss_probability`.
- Segment format is pedagogical and not compatible with the OS TCP implementation.

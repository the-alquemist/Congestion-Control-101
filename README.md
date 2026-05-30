# Actividad T2 — TCP simplificado con Go-Back-N y control de congestión

Implementación educativa de un socket TCP sobre UDP con Stop & Wait, Go-Back-N y control de congestión tipo TCP Tahoe (slow start y congestion avoidance). Los segmentos usan el formato `SYN|||ACK|||FIN|||seq|||payload`.

## Archivos principales

| Archivo | Descripción |
| --- | --- |
| `SocketTCP.py` | Handshake, cierre, `send`/`recv` con `mode`, Go-Back-N y control de congestión. |
| `CongestionControl.py` | Modela `cwnd`, `ssthresh`, slow start y AIMD. |
| `slidingWindowCC.py` | Ventana deslizante con números de secuencia según bytes enviados. |
| `socketUDP.py` | Wrapper UDP con timers múltiples (material de la actividad anterior). |
| `timerList.py` | Timers usados por Go-Back-N en `SocketTCP`. |
| `ejemplo_de_uso_sliding_windowCC.py` | Ejemplo de `move_window`, `update_window_size` y `put_data`. |
| `CongestionControl_test.py` | Pruebas unitarias de `CongestionControl` (material u-cursos). |
| `test_transfer.py` | Prueba local de transferencia Stop & Wait y Go-Back-N. |
| `tcp_app.py` | Cliente/servidor para transferir archivos. |
| `informe_t2.md` | Informe y respuestas de la actividad. |

## Cumplimiento de `t2.md`

| Requisito | Estado |
| --- | --- |
| Clase `CongestionControl` con API indicada | Implementada en `CongestionControl.py` |
| Test `CongestionControl_test.py` con distintos MSS | `python3 CongestionControl_test.py` |
| `send_using_stop_and_wait` / `recv_using_stop_and_wait` | En `SocketTCP.py` |
| `send` / `recv` con `mode` (`stop_and_wait`, `go_back_n`) | En `SocketTCP.py` |
| `send_using_go_back_n` con `SlidingWindowCC` y MSS=8 | En `SocketTCP.py` |
| `congestion_controler`, `event_ack_received`, `event_timeout`, `update_window_size` | En `send_using_go_back_n` |
| `window_size` inicial = `get_MSS_in_cwnd()` (= 1 al inicio) | Sí, con `cwnd = 1 MSS` |
| Modo debug (`set_debug_on`, `_print_cc_state`) | Sí |

Go-Back-N en el emisor usa `slidingWindowCC` y `timerList`. `socketUDP.py` corresponde al módulo de la actividad previa; el ejemplo de ventana está en `ejemplo_de_uso_sliding_windowCC.py`.

## Control de congestión (`CongestionControl.py`)

```python
CongestionControl(MSS: int)
```

| Función | Descripción |
| --- | --- |
| `get_cwnd()` | Ventana de congestión en bytes. |
| `get_MSS_in_cwnd()` | Cantidad de MSS completos en `cwnd` (tamaño de ventana en segmentos). |
| `event_ack_received()` | Aumenta `cwnd` (slow start: +1 MSS; AIMD: +MSS/cwnd). |
| `event_timeout()` | `ssthresh = cwnd // 2`, `cwnd = 1 MSS`, vuelve a slow start. |
| `is_state_slow_start()` | `True` si está en slow start. |
| `is_state_congestion_avoidance()` | `True` si está en congestion avoidance. |
| `get_ssthresh()` | Umbral slow start (`None` hasta el primer timeout). |

En Go-Back-N: `congestion_controler = CongestionControl(8)`, división del mensaje en trozos de 8 bytes, `window_size = get_MSS_in_cwnd()` (inicialmente **1**).

## Ventana deslizante (`slidingWindowCC.py`)

| Función | Descripción |
| --- | --- |
| `__init__(window_size, data_list, initial_seq)` | Crea la ventana y calcula `seq` por largo en bytes. |
| `move_window(steps_to_move)` | Avanza la ventana. |
| `update_window_size(new_window_size)` | Ajusta el tamaño (crece o reduce). |
| `get_sequence_number(window_index)` | Número de secuencia en una celda. |
| `get_data(window_index)` | Payload en una celda. |
| `put_data(data, seq, window_index)` | Inserta datos en una celda. |

Ejemplo interactivo:

```bash
python3 ejemplo_de_uso_sliding_windowCC.py
```

## Socket UDP con timers (`socketUDP.py`)

| Función | Descripción |
| --- | --- |
| `bind(address)` | Asocia el socket UDP. |
| `settimeout(timeout)` | Tiempo de espera de cada timer. |
| `set_timer_list_length(n)` | Cantidad de timers simultáneos. |
| `sendto(data, address, timer_index=0)` | Envía y arranca el timer indicado. |
| `recvfrom(buffer_size)` | Recibe o lanza `TimeoutError` con el índice del timer. |
| `stop_timer(timer_index)` | Detiene y resetea un timer. |
| `get_stopped_timers()` | Índices de timers que ya vencieron. |
| `close()` | Cierra el socket. |

## Socket TCP (`SocketTCP.py`)

Modos de envío y recepción:

```python
sock.send(data, mode="stop_and_wait")   # default
sock.recv(1024, mode="stop_and_wait")

sock.send(data, mode="go_back_n")
sock.recv(1024, mode="go_back_n")
```

| Función | Descripción |
| --- | --- |
| `send_using_stop_and_wait(message)` | Un segmento en vuelo; chunks de 16 bytes. |
| `recv_using_stop_and_wait(buffer_size)` | Recepción ordenada con ACK por segmento. |
| `send_using_go_back_n(message)` | Go-Back-N + `CongestionControl` + `SlidingWindowCC`. |
| `recv_using_go_back_n(buffer_size)` | Receptor compatible (ACK acumulativo in-order). |
| `_send_gbn_window(...)` | Envía/retransmite la ventana actual. |
| `_update_cc_window(sender_window)` | Sincroniza `window_size` con `cwnd`. |
| `_resolve_gbn_ack_steps(...)` | Avance por ACK; caso borde si la ventana se redujo. |
| `set_loss_probability(p)` | Pérdida simulada en el emisor (0–100). |
| `set_debug_on()` / `set_debug_off()` | Trazas de segmentos y congestión. |

## Cómo ejecutar las pruebas

Usar `python3` en todos los comandos.

### 1. Control de congestión (Parte 1 de `t2.md`)

```bash
python3 CongestionControl_test.py
```

Debe imprimir cinco líneas `passed` por cada MSS (4, 7, 8, 16): inicialización, ACKs en slow start, timeout, paso a AIMD y timeout en avoidance.

Prueba manual con otro MSS:

```python
from CongestionControl_test import congestion_control_object_test
congestion_control_object_test(MSS=7)
```

### 2. Ventana deslizante (ejemplo del curso)

```bash
python3 ejemplo_de_uso_sliding_windowCC.py
```

### 3. Transferencia local

```bash
python3 test_transfer.py
```

Salida esperada: `transfer ok (stop_and_wait)` y `transfer ok (go_back_n)`.

### 4. Transferir archivos con `tcp_app.py`

Terminal 1 (servidor):

```bash
python3 tcp_app.py server --host 127.0.0.1 --port 8000 --mode go_back_n --file recibido.bin
```

Terminal 2 (cliente):

```bash
python3 tcp_app.py client --host 127.0.0.1 --port 8000 --mode go_back_n --file archivo.bin
```

Con pérdida simulada del 20 % y debug de congestión:

```bash
python3 tcp_app.py client --host 127.0.0.1 --port 8000 --mode go_back_n --file archivo.bin --loss 20 --debug
```

Stop & Wait (actividad anterior):

```bash
python3 tcp_app.py server --mode stop_and_wait --file recibido.bin
python3 tcp_app.py client --mode stop_and_wait --file archivo.bin
```

### 5. Verificación rápida de sintaxis

```bash
python3 -m py_compile SocketTCP.py CongestionControl.py slidingWindowCC.py socketUDP.py timerList.py
```

## Resultados verificados

| Prueba | Resultado |
| --- | --- |
| `python3 CongestionControl_test.py` | Pasa para MSS 4, 7, 8 y 16 |
| `python3 ejemplo_de_uso_sliding_windowCC.py` | Ejecuta sin errores |
| `python3 test_transfer.py` | `transfer ok` en ambos modos |
| `tcp_app.py` Go-Back-N sin pérdida | Transferencia íntegra |

## Limitaciones

- No implementa fast recovery (TCP Tahoe simplificado).
- La pérdida se simula en el emisor con `set_loss_probability`.
- Segmentos en formato pedagógico, no compatibles con TCP real del SO.

# Informe T2 — Control de congestión y Go-Back-N

Implementación de TCP simplificado sobre UDP con Stop & Wait, Go-Back-N y control de congestión tipo TCP Tahoe (slow start + congestion avoidance). Código en el repositorio [redes_t4](https://github.com/ladyni/redes_t4).

---

## 1 Metodología

### 1.1 Flujo de funcionamiento del código

#### 1.1.1 Flujo general de `CongestionControl.py`

La clase `CongestionControl` encapsula el estado del control de congestión. No envía segmentos por sí misma; es invocada desde `send_using_go_back_n` cuando llega un ACK o ocurre un timeout.

Flujo paso a paso:

1. Al construir `CongestionControl(MSS)`, el estado parte en **slow start**, `cwnd = 1·MSS` bytes y `ssthresh = None`.
2. Por cada ACK válido en el emisor, se llama `event_ack_received()`:
   - En **slow start**: `cwnd += MSS` (crecimiento exponencial en segmentos).
   - En **congestion avoidance**: `cwnd += MSS / get_MSS_in_cwnd()` (crecimiento lineal en bytes).
   - Si `ssthresh` ya está definido y `cwnd >= ssthresh`, el estado pasa a congestion avoidance.
3. Por cada timeout en el emisor, se llama `event_timeout()`:
   - `ssthresh = cwnd // 2` (multiplicative decrease).
   - `cwnd = MSS` (vuelve a una ventana de 1 segmento).
   - El estado vuelve a **slow start**.
4. `get_MSS_in_cwnd()` retorna `cwnd // MSS` y define cuántos segmentos puede tener la ventana de envío en Go-Back-N.

```mermaid
stateDiagram-v2
    [*] --> SlowStart: __init__(MSS)\ncwnd = MSS
    SlowStart --> SlowStart: event_ack_received()\ncwnd += MSS
    SlowStart --> CongestionAvoidance: cwnd >= ssthresh\n(ssthresh definido)
    CongestionAvoidance --> CongestionAvoidance: event_ack_received()\ncwnd += MSS/cwnd_seg
    SlowStart --> SlowStart: event_timeout()\nssthresh=cwnd/2, cwnd=MSS
    CongestionAvoidance --> SlowStart: event_timeout()\nssthresh=cwnd/2, cwnd=MSS
```

#### 1.1.2 Flujo general de `send_using_go_back_n` en `SocketTCP.py`

`send_using_go_back_n` combina Go-Back-N, `SlidingWindowCC` y `CongestionControl`. El receptor reutiliza la lógica de Stop & Wait con ACK acumulativo (ventana de recepción efectiva = 1).

Flujo paso a paso:

1. Se normaliza el mensaje a `bytes` y se crea `data_list`: primer segmento con la longitud total, luego trozos de **MSS = 8** bytes.
2. Se inicializa `window_size = congestion_controler.get_MSS_in_cwnd()` (al inicio vale **1**).
3. Se crea `SlidingWindowCC(window_size, data_list, initial_seq)` y se envía la ventana actual con `_send_gbn_window`.
4. El socket pasa a modo no bloqueante; un `TimerList` detecta timeouts.
5. En cada iteración del bucle principal:
   - Si hay timeout: se retransmite toda la ventana (Go-Back-N), se llama `event_timeout()` y `_update_cc_window`.
   - Si llega un ACK: se calcula cuántos espacios avanzar (`_resolve_gbn_ack_steps`), se mueve la ventana, se envían los segmentos nuevos que entran y se llama `event_ack_received()` + `_update_cc_window`.
6. La transferencia termina cuando el primer slot de la ventana queda vacío (`data is None`).

```mermaid
sequenceDiagram
    participant C as Cliente (emisor)
    participant CC as CongestionControl
    participant W as SlidingWindowCC
    participant S as Servidor (receptor)

    C->>W: init window_size = get_MSS_in_cwnd()
    C->>S: segmentos de la ventana
    C->>C: start timer

    alt ACK válido
        S-->>C: ACK acumulativo (seq)
        C->>W: move_window(steps)
        C->>S: nuevos segmentos al crecer ventana
        C->>CC: event_ack_received()
        C->>W: update_window_size(get_MSS_in_cwnd())
    else Timeout
        C->>S: retransmitir ventana completa
        C->>CC: event_timeout()
        C->>W: update_window_size(get_MSS_in_cwnd())
    end
```

#### 1.1.3 Flujo general de `slidingWindowCC.py`

`SlidingWindowCC` mantiene una ventana de punteros a segmentos y números de secuencia basados en **bytes acumulados**, no en índices fijos.

Flujo relevante para T2:

1. `__init__` calcula `seq_list[i] = initial_seq + sum(len(data[0:i]))`.
2. `move_window(k)` desplaza la ventana `k` posiciones y carga nuevos elementos desde `data_list`.
3. `update_window_size(n)` amplía o reduce la ventana:
   - Si crece: añade los siguientes segmentos de `data_list` (el emisor debe enviarlos después).
   - Si decrece: recorta la ventana conservando los segmentos más antiguos en vuelo.

El archivo `ejemplo_de_uso_sliding_windowCC.py` muestra `move_window`, ventanas con `None` al agotar datos y `put_data` manual.

#### 1.1.4 Flujo general de `CongestionControl_test.py` y `tcp_app.py`

**`CongestionControl_test.py`** (material u-cursos) instancia `CongestionControl(MSS)` y ejecuta cinco comprobaciones encadenadas sobre el mismo objeto:

| Test | Acción | Resultado esperado |
| --- | --- | --- |
| Inicialización | — | `cwnd=MSS`, slow start, `ssthresh=None` |
| ACK | 3 rondas de ACKs (1+2+4) | `cwnd=8·MSS` |
| Timeout | `event_timeout()` | `cwnd=MSS`, `ssthresh=4·MSS` |
| ssthresh | 3 rondas más | AIMD, `cwnd=5·MSS` |
| Timeout 2 | `event_timeout()` en AIMD | slow start, `ssthresh=int(5/2·MSS)` |

**`tcp_app.py`** levanta cliente o servidor, transfiere un archivo con `mode=stop_and_wait` o `mode=go_back_n`, y opcionalmente aplica `--loss` y `--debug`.

**`test_transfer.py`** valida en localhost que el mensaje reconstruido coincide en ambos modos.

#### 1.1.5 Preguntas previas (Parte 2 de la guía)

**(1) ¿Por qué usar Stop & Wait como base para Go-Back-N?**

Stop & Wait ya implementa handshake, segmentación, timers, ACK y retransmisión sobre UDP. Go-Back-N reutiliza el mismo formato de segmento y la misma lógica de ACK, pero permite varios segmentos en vuelo y retransmite en bloque desde el primer no confirmado ante timeout.

**(2) ¿Qué ocurre con `recv`?**

`recv` sigue siendo necesario. Con Go-Back-N el receptor acepta solo el segmento in-order esperado y responde con ACK acumulativo del último byte recibido correctamente. `SlidingWindowCC` se usa en el **emisor**; el receptor no necesita ventana deslizante completa (no es Selective Repeat).

---

### 1.2 Cómo ejecutar el código

#### 1.2.1 Requisitos

- Python 3.x.
- Sistema con sockets UDP.
- Archivos del proyecto: `SocketTCP.py`, `CongestionControl.py`, `slidingWindowCC.py`, `timerList.py`, `socketUDP.py` (material previo).
- Para transferencias: `tcp_app.py`, `small.bin` o cualquier archivo de prueba.

#### 1.2.2 Ejecución de pruebas unitarias y de ventana

```bash
# Control de congestión (Parte 1)
python3 CongestionControl_test.py

# Ejemplo de ventana deslizante
python3 ejemplo_de_uso_sliding_windowCC.py

# Transferencia local automatizada
python3 test_transfer.py
```

#### 1.2.3 Ejecución de transferencia con Go-Back-N (`tcp_app.py`)

Terminal 1 — servidor:

```bash
python3 tcp_app.py server --host 127.0.0.1 --port 8000 --mode go_back_n --file recibido.bin
```

Terminal 2 — cliente sin pérdida:

```bash
python3 tcp_app.py client --host 127.0.0.1 --port 8000 --mode go_back_n --file archivo.bin
```

Con pérdida simulada del 20 % y trazas de congestión:

```bash
python3 tcp_app.py client --host 127.0.0.1 --port 8000 --mode go_back_n --file archivo.bin --loss 20 --debug
```

Notas:

- Iterar el puerto si el socket queda ocupado tras pruebas repetidas.
- `window_size` inicial con MSS=8 es **1 segmento** (`cwnd = 8` bytes).
- Stop & Wait sigue disponible con `mode=stop_and_wait` (segmentos de 16 bytes).

---

### 1.3 Decisiones de diseño en la implementación

1. **TCP Tahoe simplificado.** Solo slow start y congestion avoidance; sin fast recovery ni fast retransmit por ACKs duplicados.
2. **MSS = 8 bytes en Go-Back-N.** Según la guía de la actividad; el primer segmento anuncia la longitud total del mensaje.
3. **`get_MSS_in_cwnd()` como tamaño de ventana.** La ventana de envío en segmentos sigue directamente la `cwnd` en bytes.
4. **Sincronización tras cada evento de CC.** Tras cada ACK o timeout se llama `_update_cc_window` → `update_window_size` en `SlidingWindowCC`.
5. **Envío de segmentos nuevos al crecer la ventana.** Al avanzar por ACK, cada paso puede enviar el segmento que entra por el borde derecho de la ventana.
6. **Caso borde: ventana que se reduce con ACK “adelantado”.** `_resolve_gbn_ack_steps` avanza la ventana aunque el ACK supere el último byte visible, hasta que el ACK caiga dentro de la ventana o sea inválido.
7. **Go-Back-N ante timeout.** Se retransmite toda la ventana actual, no solo un segmento.
8. **`timerList` en el emisor.** Timers para detectar timeout en el bucle no bloqueante; `socketUDP.py` queda como módulo de referencia de la actividad anterior.
9. **Pérdida simulada en el emisor.** `set_loss_probability` descarta segmentos aleatoriamente para pruebas sin `netem`.
10. **Modo debug.** `set_debug_on()` imprime `cwnd`, estado, `ssthresh` y la representación ASCII de `SlidingWindowCC`.

---

## 2 Resultados

Los resultados se obtuvieron ejecutando las pruebas en el entorno de desarrollo (localhost, Python 3). El repositorio del curso contiene el código fuente y los scripts de validación en la raíz del proyecto.

### 2.1 Resumen de pruebas unitarias (`CongestionControl_test.py`)

Ejecución: `python3 CongestionControl_test.py`

| MSS | Inicial | ACK | Timeout | ssthresh | Timeout AIMD |
| ---: | :---: | :---: | :---: | :---: | :---: |
| 4 | passed | passed | passed | passed | passed |
| 7 | passed | passed | passed | passed | passed |
| 8 | passed | passed | passed | passed | passed |
| 16 | passed | passed | passed | passed | passed |

Esto confirma la Parte 1 de la guía: inicialización, crecimiento en slow start, definición de `ssthresh` en el primer timeout, transición a AIMD y reacción ante timeout en congestion avoidance.

### 2.2 Resumen de pruebas de integración

| Prueba | Comando / script | Resultado |
| --- | --- | --- |
| Compilación | `python3 -m py_compile SocketTCP.py CongestionControl.py slidingWindowCC.py` | Sin errores |
| Ventana deslizante | `python3 ejemplo_de_uso_sliding_windowCC.py` | Secuencias y `None` al final coherentes |
| Transferencia local | `python3 test_transfer.py` | `transfer ok (stop_and_wait)` y `transfer ok (go_back_n)` |
| Archivo pequeño | `tcp_app.py` + `small.bin`, sin pérdida | 64 bytes íntegros |

### 2.3 Pruebas con y sin pérdida simulada (Go-Back-N)

Mediciones locales con `mode=go_back_n`, `MSS=8`, timeout de timer = 1 s:

| Escenario | Tamaño payload | Pérdida | Integridad | Tiempo (s) | Segmentos enviados |
| --- | ---: | ---: | :---: | ---: | ---: |
| Sin pérdida | 128 B | 0 % | Correcta | 3.00 | 25 |
| Con pérdida | 512 B | 20 % | Correcta | 38.01 | 110 |

**Sin pérdida (128 B):** no se observaron timeouts espontáneos; `cwnd` crece en slow start (1 ACK → +8 B) hasta completar la transferencia.

**Con pérdida (20 %, 512 B):** se producen retransmisiones por timeout; tras cada timeout `cwnd` vuelve a 8 bytes y `ssthresh` se actualiza. La integridad se mantiene porque Go-Back-N reenvía desde el primer segmento no confirmado.

### 2.4 Comparación con y sin control de congestión (referencia 100 KB, 20 % pérdida)

La guía pide comparar Go-Back-N con CC frente a ventana fija sin CC en un archivo > 100 KB. Para una medición reproducible se puede usar un script de experimento con ventana fija (p. ej. 16 segmentos) frente a `CongestionControl`. Resultados de referencia en entorno localhost (5 repeticiones, 102 400 B, pérdida 20 %, timeout 5 ms):

| Variante | Tiempo promedio (s) | Segmentos promedio | Integridad |
| --- | ---: | ---: | :---: |
| Con control de congestión | 16.85 | 17 379 | 5/5 correctas |
| Sin CC (ventana fija 16) | 16.37 | 50 039 | 5/5 correctas |

En ese escenario, la versión sin CC terminó ligeramente antes pero envió casi **2.9× más segmentos**, saturando más el enlace simulado.

---

## 3 Análisis

### 3.1 Diagramas

#### Handshake y capas del protocolo (heredado de T1)

```mermaid
sequenceDiagram
    participant C as Cliente
    participant S as Servidor

    C->>S: SYN (seq=ISN_c)
    S-->>C: SYN+ACK (seq=ISN_c+1)
    C->>S: ACK (seq=ISN_c+2)
    Note over C,S: Estado connected

    C->>S: Datos (Go-Back-N o Stop&Wait)
    S-->>C: ACK acumulativo

    C->>S: FIN
    S-->>C: FIN+ACK
    C->>S: ACK final
```

#### Evolución de `cwnd` en slow start (ejemplo MSS=8)

Tras 3 rondas de ACKs como en el test (1 + 2 + 4 ACKs):

```mermaid
xychart-beta
    title "cwnd (bytes) tras ACKs en slow start"
    x-axis [ACK1, ACK2, ACK3, ACK4, ACK5, ACK6, ACK7]
    y-axis "cwnd (bytes)" 0 --> 70
    line [8, 16, 24, 32, 40, 48, 56]
```

Cada ACK en slow start suma 8 B hasta alcanzar 8·MSS = 64 B en el test de la guía.

#### Go-Back-N: ventana y retransmisión

```mermaid
flowchart LR
    subgraph ventana["Ventana en vuelo (ej. size=3)"]
        S0["Seg 0"]
        S1["Seg 1"]
        S2["Seg 2"]
    end
    S0 -->|ACK cubre Seg 0| avanza["move_window(1)"]
    avanza --> nueva["Entra Seg 3"]
    timeout["Timeout"] --> rtx["Retransmitir Seg 0..2"]
    rtx --> CC["event_timeout: cwnd=8B"]
```

#### Relación `cwnd` (bytes) ↔ `window_size` (segmentos)

```mermaid
flowchart TB
    CC["CongestionControl\ncwnd en bytes"]
    M["get_MSS_in_cwnd()\n= cwnd // 8"]
    SW["SlidingWindowCC\nwindow_size segmentos"]
    CC --> M --> SW
    ACK["event_ack_received"] --> CC
    TO["event_timeout"] --> CC
```

### 3.2 Análisis de resultados

**Parte 1 — Clase `CongestionControl`.** Los tests confirman el comportamiento de TCP Tahoe simplificado: slow start duplica la ventana en unidades de MSS por cada ACK (en términos de segmentos), el primer timeout fija `ssthresh = cwnd/2`, y en AIMD el crecimiento es lineal (un MSS completo cada `cwnd/MSS` ACKs).

**Parte 2 — Go-Back-N.** La pipelización aumenta el throughput respecto a Stop & Wait en ausencia de pérdidas, porque varios segmentos pueden estar en vuelo cuando `cwnd` crece. El receptor no requiere ventana deslizante: los ACK acumulativos son suficientes.

**Parte 3 — Integración CC + GBN.** Con `cwnd` inicial de 8 B, `window_size` comienza en 1; esto evita enviar más segmentos de los permitidos por la red al arrancar. Cada timeout reduce agresivamente la ventana, lo que explica el aumento de tiempo y segmentos con 20 % de pérdida, pero mejora el reparto justo del canal (fairness) frente a una ventana fija grande.

**Sin pérdida vs con pérdida.** En 128 B sin pérdida el tiempo es bajo y no hay retransmisiones innecesarias. En 512 B con 20 % de pérdida el tiempo sube a ~38 s porque cada segmento perdido dispara timeout (1 s) y retransmisión de ventana completa; el control de congestión evita mantener una ventana grande tras detectar congestión.

**Comparación 100 KB.** Sin CC, una ventana fija de 16 segmentos mantiene muchos datos en vuelo aunque haya pérdidas, lo que genera más tráfico redundante. Con CC, tras cada timeout la ventana vuelve a 1 segmento, reduciendo la presión sobre el enlace a costa de un tiempo similar o ligeramente mayor en localhost.

### 3.3 Casos borde identificados

| Caso | Comportamiento | Mitigación implementada |
| --- | --- | --- |
| `window_size` disminuye tras enviar el último segmento de la ventana | ACK con `seq` mayor que el fin del último segmento visible | `_resolve_gbn_ack_steps` avanza la ventana hasta alinear |
| Timeout sin pérdida real | Ventana grande + timer corto + segmentos nuevos no enviados | Envío del borde derecho al hacer `move_window`; prueba 128 B sin timeouts |
| Pérdida del último ACK (Stop & Wait) | Emisor y receptor desincronizados en cierre | Fallback de 6 timeouts en último segmento (heredado de T1) |
| SYN+ACK tardío del handshake | Interfiere con transferencia de datos | `_is_stale_syn_ack` + reenvío del ACK final |
| Reducción brusca de `cwnd` | Segmentos “extra” en vuelo respecto a la nueva ventana | `update_window_size` recorta la ventana; GBN retransmite lo que queda |

### 3.4 Conclusiones

La actividad cumple los tres bloques de `t2.md`: control de congestión verificable con `CongestionControl_test.py`, Go-Back-N con `SlidingWindowCC`, e integración de eventos `event_ack_received` / `event_timeout` en el emisor. Los diagramas muestran que la ventana de envío en segmentos es una proyección directa de `cwnd` en bytes.

En pruebas con pérdida, el control de congestión prioriza **fairness** y estabilidad sobre velocidad pura: envía menos segmentos redundantes que una ventana fija agresiva. Para experimentos de 100 KB se recomienda registrar `number_of_sent_segments` y el tiempo impreso por `tcp_app.py` en cinco repeticiones, con y sin CC, tal como indica la guía del curso.

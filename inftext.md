1 Metodolog´ıa
1.1 Flujo de funcionamiento del c´odigo
1.1.1 Flujo general de socket tcp.py
El archivo socket tcp.py implementa una abstracci´on de tipo TCP sobre UDP, con soporte para conexi´on,
env´ıo confiable, recepci´on segmentada y cierre ordenado. La clase principal es SocketTCP, que encapsula un
socket UDP y expone una interfaz similar a TCP.
El flujo general es el siguiente:
1. Se crea una instancia de SocketTCP, la cual inicializa un socket UDP, contadores de secuencia, estado
de conexi´on y buffers internos.
2. En el lado servidor, bind() asocia el socket a un host y puerto locales y cambia el estado a listening.
3. En el lado cliente, connect() inicia el establecimiento de conexi´on:
• Genera un n´umero inicial de secuencia.
• Env´ıa un segmento SYN.
• Espera un SYN+ACK del servidor.
• Env´ıa el ACK final y cambia el estado a connected.
4. En el lado servidor, accept() espera un SYN entrante, crea un nuevo socket para atender la conexi´on,
responde con SYN+ACK y espera el ACK final del cliente.
5. Para el env´ıo de datos, send():
• Acepta datos tipo str o tipo bytes.
• Codifica el mensaje si es necesario.
• Env´ıa primero un segmento con la longitud total del mensaje.
• Divide el payload en bloques de 16 bytes.
• Env´ıa cada segmento usando una estrategia stop-and-wait.
• Reintenta el env´ıo si no llega el ACK esperado.
6. Para la recepci´on, recv(buffer size):
• Verifica que la conexi´on est´e activa.
• Lee primero el segmento que anuncia la longitud total del mensaje.
• Acumula fragmentos en un buffer interno.
• Devuelve parcialidades si el buffer size solicitado es menor al mensaje completo.
• Reconoce segmentos duplicados y responde con ACK sin duplicar contenido.
7. El cierre tambi´en est´a dividido por rol:
• close() implementa el cierre activo desde el cliente.
• recv close() implementa el cierre pasivo desde el servidor.
En ambos casos se intercambian segmentos FIN, FIN+ACK y el ACK final.
8. Finalmente, el socket se cierra de forma ordenada y el estado pasa a closed.
FCFM 1 Universidad de Chile
1.1 Flujo de funcionamiento del c´odigo
1.1.2 Flujo general de test final client.py
El programa test final client.py implementa el cliente final de pruebas. Su objetivo es leer un archivo
desde la entrada est´andar redirigida con < y enviarlo al servidor mediante SocketTCP.
Flujo paso a paso:
1. Se validan los argumentos opcionales de entrada:
• host con valor por defecto localhost.
• port con valor por defecto 8000.
2. Antes de continuar, el programa verifica que stdin no sea interactivo. Si no existe redirecci´on o pipe,
el script termina con error, ya que est´a dise˜nado para ejecutarse como:
python3 test_final_client.py <optional_host> <optional_port> < input_34.txt
3. El cliente lee todo el contenido desde stdin.
4. Se crea una instancia de SocketTCP y se ejecuta connect() contra el servidor.
5. Si la entrada tiene contenido, se env´ıa con send().
6. Se cierra la conexi´on con close().
1.1.3 Flujo general de test final server.py
El programa test final server.py implementa el servidor final de pruebas. Su prop´osito es recibir un
mensaje de 34 bytes en varias llamadas a recv(17) y verificar que el contenido recibido coincida con
input 34.txt.
Flujo paso a paso:
1. Se valida el argumento opcional port, con valor por defecto 8000.
2. Se carga el archivo input 34.txt para obtener el mensaje esperado.
3. Se crea una instancia de SocketTCP y se llama a bind(("localhost", port)).
4. El servidor espera una conexi´on entrante con accept().
5. Una vez establecida la conexi´on, recibe datos en un ciclo con recv(17) hasta reconstruir el mensaje
completo.
6. Se compara el contenido recibido con el archivo esperado:
• Si coinciden, la prueba se considera aprobada.
• Si no coinciden, la prueba falla.
7. Finalmente, el servidor ejecuta recv close() para cerrar la conexi´on de forma ordenada.
FCFM 2 Universidad de Chile
1.2 Como ejecutar el c´odigo
1.2 Como ejecutar el c´odigo
1.2.1 Requisitos
• Python 3.x.
• Sistema con soporte de sockets UDP.
• Archivos de prueba presentes en el directorio del proyecto, especialmente input 34.txt y input 30.txt.
1.2.2 Ejecuci´on del servidor principal (test final server.py)
Uso recomendado:
python3 test_final_server.py [port] [expected_txt_message]
Si no se indica un puerto, el programa usa 8000 por defecto. El mensaje es obligatorio.
1.2.3 Ejecuci´on del cliente principal (test final client.py)
Uso recomendado:
python3 test_final_client.py [host] [port] < input_34.txt
Tambi´en puede usarse con otros archivos de entrada:
python3 test_final_client.py [host] [port] < input_30.txt
Notas importantes de ejecuci´on:
• Se recomienda iterar el puerto en cada intento, el cierre no siempre es completo.
• host es opcional y por defecto igual a localhost.
• port es opcional y por defecto igual a 8000.
• Si el script se ejecuta sin < archivo, termina con error antes de intentar conectarse.
FCFM 3 Universidad de Chile
1.3 Decisiones de dise˜no en la implementaci´on
1.3 Decisiones de dise˜no en la implementaci´on
1. Abstracci´on TCP sobre UDP.
Se implement´o SocketTCP sobre socket.SOCK DGRAM para simular conexi´on, control de secuencia y
cierre ordenado sin usar TCP real.
2. Establecimiento de conexi´on con handshake expl´ıcito.
El intercambio SYN / SYN+ACK / ACK permite validar el estado de ambos extremos antes de transmitir
datos.
3. Env´ıo confiable con stop-and-wait.
Cada segmento espera su ACK correspondiente antes de avanzar, lo que simplifica la detecci´on de p´erdida
y reintentos.
4. Se˜nalizaci´on de tama˜no (stop-and-wait).
El primer segmento comunica la longitud total del payload.
5. Segmentaci´on fija de 16 bytes.
El payload se divide en bloques de 16 bytes para facilitar pruebas de fragmentaci´on y recepci´on parcial.
6. Recepci´on con buffer interno.
recv(buffer size) puede devolver solo una parte del mensaje y conservar el resto para llamadas
posteriores.
7. Manejo de duplicados y paquetes tard´ıos.
El c´odigo reconoce segmentos duplicados y responde con ACK sin insertar contenido repetido en el
buffer.
8. Separaci´on entre cierre activo y pasivo.
El cliente usa close() y el servidor usa recv close(), manteniendo roles claros durante el cierre.
9. Reintentos y tolerancia a p´erdida.
Se usan timeouts para evitar bloqueos indefinidos ante p´erdidas de paquetes o retrasos en la red.
FCFM 4 Universidad de Chile
2 Resultados
Los resultados de esta actividad fueron subidos al repositorio p´ublico disponible en: https://github.
com/the-alquemist/TCP-UDP-101/tree/main/logs. El c´odigo principal se encuentra en el nivel ra´ız del
repositorio, junto con los archivos de prueba y los scripts auxiliares utilizados para validar la implementaci´on
de SocketTCP. La ejecuci´on de los programas se realiza desde este mismo nivel, y es recomendable iterar los
puertos en cada prueba, para evadir desocupaci´on incompleta.
2.1 Resumen de Logs
La carpeta logs contiene registros de ejecuci´on para distintos escenarios de prueba del protocolo TCP-like
implementado sobre UDP.
Estructura
• final test 30/ — Pruebas finales con input 30.txt
• final test 34/ — Pruebas finales con input 34.txt
Casos de prueba
• Handshake:
– Verificar three-way handshake (SYN / SYN+ACK / ACK).
– Objetivo: conexi´on estable sin retransmisiones en condiciones no perdidas.
• Env´ıo y recepci´on b´asica:
– Probar send() y recv() con mensaje que cabe en un segmento.
– Objetivo: validar ACK por segmento y contadores de secuencia.
• Recepci´on fragmentada:
– Enviar mensajes que se dividen en varios segmentos; llamar a recv(buffer size) repetidamente.
– Objetivo: comprobar devoluci´on parcial y reconstrucci´on completa en el buffer interno.
• Cierre ordenado:
– Probar cierre activo (close()) y pasivo (recv close()), incluyendo timeouts y retransmisiones.
– Objetivo: validar la secuencia FIN / FIN+ACK / ACK y tolerancia a p´erdida.
• Tests finales por tama˜no:
– Validaci´on con entrada de 30 bytes (input 30.txt) y con entrada de 34 bytes (input 34.txt).
– Objetivo: asegurar comportamiento correcto en ambos tama˜nos para probar requisito 2n y no
m´ultiplo de 16.
Nota: cada prueba se ejecut´o en variantes con y sin p´erdida (ver logs). Las pruebas finales representan los
tests solicitados al final de la actividad. Las pruebas beta representan los tests desarrollados y ejecutados a
medida que se implementaba el c´odigo.
FCFM 5 Universidad de Chile
3 An´alisis
Diagramas solicitados A continuaci´on se adjuntan los diagramas solicitados:
Figura 1: TCP Socket Handshake
Figura 2: Caso borde de p´erdida del ACK final en Handshake
Casos borde Se identificaron los siguientes eventos: p´erdida de paquetes durante el handshake (incluida
la p´erdida del ACK final), segmentos duplicados, comportamiento de recv() cuando buffer size es menor
que la longitud del mensaje, p´erdida del ACK del segmento final, reordenamiento o p´erdida en el intercambio
de cierre FIN-ACK y paquetes llegados desde puertos distintos durante el cierre.
FCFM 6 Universidad de Chile
La implementaci´on mitiga estos problemas con reintentos del handshake (sumado a retransmisi´on del ACK
final y captaci´on de SYN + ACKs por send() y recv()), re-ACK de segmentos duplicados, segmentaci´on fija
y buffering para soportar recv() parcial, y un fallback por timeouts para el ACK final.
Este ´ultimo fue un problema interesante de resolver y se opt´o por identificar el ´ultimo segmento a enviar
(por parte del emisor), para as´ı ejecutar un timeout de 6 intentos en caso de no recibir ning´un ACK final por
parte del receptor. En este escenario, al perderse el ´ultimo ACK, el receptor al recibir el ´ultimo byte (gracias
a el c´alculo de los bytes restantes dada la etiqueta del primer segmento emitido) pasaba inmediatamente a
proceso de cierre, esperando un FIN que no iba a llegar del emisor dado que este ´ultimo estaba loopeando
en estado de emisi´on del ´ultimo segmento, para recibir el ´ultimo ACK. Si bien esto soluciona el problema,
se podr´ıa optimizar mejor iterando con el tiempo de los timeouts. Se adjunta una figura abajo de la causa
del problema.
Figura 3: Caso borde de p´erdida del ACK final de Stop AND Wait
import socket
import time
from dnslib import DNSRecord, QTYPE
from collections import Counter

IP_VM = '0.0.0.0'
PORT_VM = 8000
ROOT_DNS = '192.33.4.12'
DNS_PORT = 53
BUFFER_SIZE = 4096
TTL_CACHE = 60

historial_consultas: list[str] = []
cache_datos: dict[str, dict] = {}


def parsear_dns(datos: bytes) -> DNSRecord | None:
    try:
        return DNSRecord.parse(datos)
    except Exception as e:
        print(f"Error al parsear mensaje: {e}")
        return None


def obtener_tops() -> list[str]:
    conteo = Counter(historial_consultas[-20:])
    return [dominio for dominio, _ in conteo.most_common(3)]


def enviar_consulta(mensaje: bytes, ip: str) -> tuple[bytes, DNSRecord] | None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3)
    try:
        sock.sendto(mensaje, (ip, DNS_PORT))
        respuesta_bytes, _ = sock.recvfrom(BUFFER_SIZE)
        return respuesta_bytes, DNSRecord.parse(respuesta_bytes)
    except Exception:
        return None
    finally:
        sock.close()


def resolver(mensaje_consulta: bytes, ip_objetivo: str = ROOT_DNS, ns_nombre: str = '.') -> bytes | None:
    query_obj = DNSRecord.parse(mensaje_consulta)
    qname = str(query_obj.q.qname)

    print(f"(debug) Consultando '{qname}' a '{ns_nombre}' con dirección IP '{ip_objetivo}'")

    # a.- Enviar mensaje al servidor DNS
    resultado = enviar_consulta(mensaje_consulta, ip_objetivo)
    if resultado is None:
        return None
    respuesta_bytes, res_obj = resultado

    # b.- Si Answer tiene tipo A, retornar la respuesta
    for record in res_obj.rr:
        if record.rtype == QTYPE.A:
            return respuesta_bytes

    # c.- Si Authority tiene NS (delegación), buscar IP en Additional
    ns_records = [r for r in res_obj.auth if r.rtype == QTYPE.NS]
    if not ns_records:
        return None

    # c.i.- Buscar glue record (tipo A) en Additional
    for add_record in res_obj.ar:
        if add_record.rtype == QTYPE.A:
            return resolver(mensaje_consulta, str(add_record.rdata), str(add_record.rname))

    # c.ii.- No hay glue: resolver el nombre del NS recursivamente
    for ns_record in ns_records:
        ns_domain = str(ns_record.rdata)
        ns_query = DNSRecord.question(ns_domain)
        ns_res_bytes = resolver(ns_query.pack())

        if ns_res_bytes:
            ns_res_obj = DNSRecord.parse(ns_res_bytes)
            for rr in ns_res_obj.rr:
                if rr.rtype == QTYPE.A:
                    return resolver(mensaje_consulta, str(rr.rdata), ns_domain)

    return None


def main() -> None:
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_sock.bind((IP_VM, PORT_VM))
    print(f"Resolver escuchando en {IP_VM}:{PORT_VM}...")

    while True:
        datos_cliente, addr = server_sock.recvfrom(BUFFER_SIZE)

        consulta_obj = parsear_dns(datos_cliente)
        if not consulta_obj:
            continue

        qname = str(consulta_obj.q.qname)
        historial_consultas.append(qname)

        tops = obtener_tops()
        respuesta_final = None
        ahora = time.time()

        if qname in tops and qname in cache_datos:
            info = cache_datos[qname]
            if ahora - info['timestamp'] < TTL_CACHE:
                print(f"(debug) [CACHE] Respondiendo '{qname}' desde memoria.")
                respuesta_final = info['datos']
            else:
                print(f"(debug) [CACHE] Registro para '{qname}' expirado. Refrescando...")
                respuesta_final = resolver(datos_cliente)
                if respuesta_final:
                    cache_datos[qname] = {'datos': respuesta_final, 'timestamp': ahora}
        else:
            respuesta_final = resolver(datos_cliente)
            if respuesta_final and qname in tops:
                cache_datos[qname] = {'datos': respuesta_final, 'timestamp': ahora}

        if respuesta_final:
            resp_final_obj = DNSRecord.parse(respuesta_final)
            resp_final_obj.header.id = consulta_obj.header.id
            server_sock.sendto(resp_final_obj.pack(), addr)


if __name__ == "__main__":
    main()

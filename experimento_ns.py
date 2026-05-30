"""
Experimento: consultar el mismo dominio varias veces y observar
si el resolver siempre pregunta a los mismos Name Servers.
"""
import socket
from dnslib import DNSRecord, QTYPE

DOMAIN = "www.uchile.cl"
RESOLVER_IP = "127.0.0.1"
RESOLVER_PORT = 8000
NUM_QUERIES = 10


def query_resolver(domain: str) -> list[str]:
    q = DNSRecord.question(domain)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(10)
    try:
        sock.sendto(q.pack(), (RESOLVER_IP, RESOLVER_PORT))
        data, _ = sock.recvfrom(4096)
        resp = DNSRecord.parse(data)
        return [str(rr.rdata) for rr in resp.rr if rr.rtype == QTYPE.A]
    except socket.timeout:
        return []
    finally:
        sock.close()


for i in range(1, NUM_QUERIES + 1):
    print(f"\n===== Consulta #{i} a '{DOMAIN}' =====")
    ips = query_resolver(DOMAIN)
    print(f"Respuesta: {', '.join(ips) if ips else 'sin respuesta'}")

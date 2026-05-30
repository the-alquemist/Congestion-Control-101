"""
Test script que simula dig para probar el resolver DNS.
Envía queries UDP al resolver en localhost:8000 y muestra la respuesta.
"""
import socket
import sys
from dnslib import DNSRecord, QTYPE


def query_resolver(domain: str, ip: str = "127.0.0.1", port: int = 8000) -> DNSRecord | None:
    q = DNSRecord.question(domain)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(10)
    try:
        sock.sendto(q.pack(), (ip, port))
        data, _ = sock.recvfrom(4096)
        return DNSRecord.parse(data)
    except socket.timeout:
        print(f"  TIMEOUT: sin respuesta para '{domain}'")
        return None
    finally:
        sock.close()


def extract_a_records(response: DNSRecord) -> list[str]:
    return [str(rr.rdata) for rr in response.rr if rr.rtype == QTYPE.A]


def test_domain(domain: str, expected_ip: str | None = None) -> bool:
    print(f"\n--- dig -p8000 @127.0.0.1 {domain} ---")
    response = query_resolver(domain)
    if response is None:
        print("  FAIL: no se recibio respuesta")
        return False

    ips = extract_a_records(response)
    if not ips:
        print(f"  FAIL: respuesta recibida pero sin registros A")
        print(f"  Header: {response.header}")
        return False

    print(f"  Respuesta: {', '.join(ips)}")
    if expected_ip:
        if expected_ip in ips:
            print(f"  OK: IP esperada '{expected_ip}' encontrada")
            return True
        else:
            print(f"  FAIL: se esperaba '{expected_ip}', se obtuvo {ips}")
            return False
    print(f"  OK: se obtuvo respuesta con {len(ips)} registro(s) A")
    return True


def test_cache(domain: str) -> bool:
    print(f"\n--- Test cache: consultar '{domain}' dos veces ---")
    r1 = query_resolver(domain)
    if r1 is None:
        print("  FAIL: primera consulta sin respuesta")
        return False
    ips1 = extract_a_records(r1)
    print(f"  Primera consulta: {', '.join(ips1)}")

    r2 = query_resolver(domain)
    if r2 is None:
        print("  FAIL: segunda consulta sin respuesta")
        return False
    ips2 = extract_a_records(r2)
    print(f"  Segunda consulta (deberia usar cache): {', '.join(ips2)}")

    if ips1 == ips2:
        print("  OK: misma IP en ambas consultas (revisar debug del resolver para confirmar cache)")
        return True
    else:
        print(f"  WARN: IPs difieren: {ips1} vs {ips2}")
        return False


def main() -> None:
    results: list[tuple[str, bool]] = []

    # Pruebas de funcionalidad del enunciado
    results.append(("eol.uchile.cl resuelve",
                     test_domain("eol.uchile.cl")))

    results.append(("www.uchile.cl -> 200.89.76.36",
                     test_domain("www.uchile.cl", "200.89.76.36")))

    results.append(("cc4303.bachmann.cl -> 104.248.65.245",
                     test_domain("cc4303.bachmann.cl", "104.248.65.245")))

    # Test de cache
    results.append(("cache eol.uchile.cl",
                     test_cache("eol.uchile.cl")))

    # Resumen
    print("\n" + "=" * 50)
    print("RESUMEN")
    print("=" * 50)
    passed = 0
    for name, ok in results:
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name}")
        if ok:
            passed += 1
    print(f"\n  {passed}/{len(results)} tests pasaron")

    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()

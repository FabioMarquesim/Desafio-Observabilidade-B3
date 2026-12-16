import requests

BASE_URL = "http://127.0.0.1:5000/stream/authorize"


def autorizar_stream(
    user_id: str,
    movie_id: str,
    bandwidth_mbps: float | None = None,
    load: float | None = None,
) -> dict:
    """Envia uma requisição GET para /stream/authorize e retorna o resultado."""
    params = {
        "user_id": user_id,
        "movie_id": movie_id,
    }
    if bandwidth_mbps is not None:
        params["bandwidth_mbps"] = bandwidth_mbps
    if load is not None:
        params["load"] = load

    try:
        resp = requests.get(BASE_URL, params=params, timeout=5)
        dados = resp.json()
        return {
            "http_status": resp.status_code,
            "data": dados,
        }
    except requests.Timeout:
        return {"http_status": None, "error": "timeout_ao_conectar_no_servico"}
    except requests.RequestException as exc:
        return {"http_status": None, "error": f"erro_de_rede: {exc}"}


if __name__ == "__main__":
    # Teste 1: cenário ideal (4k)
    res1 = autorizar_stream("u1", "m1", bandwidth_mbps=50, load=0.2)
    print("Teste 1:", res1)

    # Teste 2: pico de carga degradando para 720p
    res2 = autorizar_stream("u1", "m1", bandwidth_mbps=50, load=0.9)
    print("Teste 2:", res2)

    # Teste 3: assinatura inativa (esperado 403)
    res3 = autorizar_stream("u4", "m1")
    print("Teste 3:", res3)
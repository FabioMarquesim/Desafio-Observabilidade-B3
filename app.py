

import os
import random
import time
from flask import Flask, jsonify, request

app = Flask(__name__)

# Base simulada de usuários contendo status da assinatura, resolução máxima do plano
# e uma velocidade padrão de banda para facilitar testes sem informar todos os parâmetros.
USERS = {
    "u1": {"active": True, "max_plan": "4k", "default_bandwidth_mbps": 45.0},
    "u2": {"active": True, "max_plan": "4k", "default_bandwidth_mbps": 12.0},
    "u3": {"active": True, "max_plan": "1080p", "default_bandwidth_mbps": 30.0},
    "u4": {"active": False, "max_plan": "4k", "default_bandwidth_mbps": 50.0},
}

# Catálogo simulado de filmes para verificar se o título existe e está disponível.
MOVIES = {
    "m1": {"title": "Sci-Fi Epic: Part II", "available": True},
    "m2": {"title": "Classic Movie", "available": True},
}

# Ordem decrescente de qualidade: índice 0 é a maior resolução e índice 2 é a menor.
RESOLUTION_ORDER = ["4k", "1080p", "720p"]


def get_client_bandwidth_mbps() -> float:
    """
    Determina a banda de internet simulada do cliente em Mbps.

    Prioridade de origem:
    1. Parâmetro `bandwidth_mbps` na query string (garantindo que não seja negativo).
    2. Banda padrão associada ao `user_id` na tabela USERS.
    3. Valor aleatório entre 4.0 e 60.0 Mbps caso seja um usuário não cadastrado.
    """
    raw = request.args.get("bandwidth_mbps")
    if raw is not None:
        try:
            # Evita valores negativos caso alguém passe um número inválido/menor que zero.
            return max(0.0, float(raw))
        except ValueError:
            # Fallback seguro para 10.0 Mbps se o parâmetro não puder ser convertido em float.
            return 10.0

    user_id = request.args.get("user_id", "")
    if user_id in USERS:
        return USERS[user_id]["default_bandwidth_mbps"]

    # Simula uma conexão variável para usuários não listados explicitamente.
    return round(random.uniform(4.0, 60.0), 1)


def get_server_load() -> float:
    """
    Simula a carga atual do servidor em uma escala de 0.0 (ocioso) a 1.0 (saturação total).

    Permite controlar o cenário pelo parâmetro `load` na URL ou pela variável de
    ambiente `SIMULATED_SERVER_LOAD`. Se nenhum dos dois for fornecido, sorteia um valor
    para simular flutuações de tráfego.
    """
    raw_load = request.args.get("load") or os.getenv("SIMULATED_SERVER_LOAD")
    if raw_load is not None:
        try:
            # Limita o valor ao intervalo válido [0.0, 1.0].
            return min(1.0, max(0.0, float(raw_load)))
        except ValueError:
            # Se o valor for inválido, segue para a simulação aleatória.
            pass

    return round(random.uniform(0.1, 0.95), 2)


def validate_user_and_movie(user_id: str, movie_id: str) -> tuple[bool, str | None, dict]:
    """
    Valida se o usuário existe, se a assinatura está ativa e se o filme está disponível.

    Retorna uma tupla `(valido, motivo_erro, dados_usuario)`:
    - Quando válido: `(True, None, user_dict)`
    - Quando inválido: `(False, codigo_motivo, {})`
    """
    user = USERS.get(user_id)
    movie = MOVIES.get(movie_id)

    # Verifica existência do usuário antes de acessar campos como `active` ou `max_plan`.
    if not user:
        return False, "user_not_found", {}
    if not user["active"]:
        return False, "subscription_inactive", {}
    if not movie or not movie["available"]:
        return False, "movie_unavailable", {}

    return True, None, user


def decide_resolution(max_plan: str, bandwidth_mbps: float, load: float) -> tuple[str, str]:
    """
    Calcula a resolução final da transmissão e o motivo da escolha.

    A decisão acontece em duas etapas principais:
    1. Define o teto inicial cruzando a banda do cliente (4K >= 25 Mbps, 1080p >= 8 Mbps,
       720p abaixo disso) com o plano máximo do usuário. Como `RESOLUTION_ORDER` vai do
       maior para o menor, usar `max(plan_idx, bw_idx)` escolhe a resolução mais restritiva
       (maior índice).
    2. Aplica a degradação graciosa conforme a carga do servidor (`load`), reduzindo
       resoluções altas durante picos de acesso em vez de falhar a requisição.

    Retorna `(resolução_escolhida, motivo_da_decisao)`.
    """
    # Etapa 1: define qual resolução a conexão do cliente suporta sem engasgos.
    if bandwidth_mbps >= 25.0:
        allowed_by_bandwidth = "4k"
    elif bandwidth_mbps >= 8.0:
        allowed_by_bandwidth = "1080p"
    else:
        allowed_by_bandwidth = "720p"

    # Se `max_plan` for desconhecido, cai no índice 2 ("720p") por segurança.
    plan_idx = RESOLUTION_ORDER.index(max_plan) if max_plan in RESOLUTION_ORDER else 2
    bw_idx = RESOLUTION_ORDER.index(allowed_by_bandwidth)

    # Maior índice significa menor qualidade; pegamos o máximo para respeitar ambos os limites.
    chosen_idx = max(plan_idx, bw_idx)
    reason = "optimal_for_user_and_bandwidth"

    if bw_idx > plan_idx:
        reason = "capped_by_user_plan"
    elif allowed_by_bandwidth != "4k":
        reason = "capped_by_bandwidth"

    # Etapa 2: degradação graciosa durante o pico de acessos ("Premiere Rush").
    if load >= 0.85:
        # Sobrecarga crítica: limita a 720p para preservar estabilidade geral.
        cap_idx = RESOLUTION_ORDER.index("720p")
        if chosen_idx < cap_idx:
            chosen_idx = cap_idx
            reason = "degraded_high_server_load_720p_cap"
    elif load >= 0.60:
        # Carga elevada: bloqueia 4K e permite até 1080p.
        cap_idx = RESOLUTION_ORDER.index("1080p")
        if chosen_idx < cap_idx:
            chosen_idx = cap_idx
            reason = "degraded_elevated_server_load_1080p_cap"

    return RESOLUTION_ORDER[chosen_idx], reason


@app.get("/stream/authorize")
def authorize_stream():
    """
    Endpoint principal de autorização de streaming.

    Fluxo:
    1. Lê e valida os parâmetros obrigatórios `user_id` e `movie_id` (retorna 400 se ausentes).
    2. Coleta os sinais simulados de carga do servidor e banda do cliente.
    3. Valida usuário e filme (retorna 403 se assinatura inativa ou 404 se não encontrado).
    4. Decide a resolução final aplicando degradação graciosa quando necessário.
    5. Retorna o JSON com a autorização, qualidade escolhida e telemetria básica.
    """
    start_time = time.perf_counter()
    user_id = (request.args.get("user_id") or "").strip()
    movie_id = (request.args.get("movie_id") or "").strip()

    # Garante que ambos os identificadores foram informados antes de prosseguir.
    if not user_id or not movie_id:
        return jsonify({
            "authorized": False,
            "error": "missing_parameters",
            "message": "Os parâmetros 'user_id' e 'movie_id' são obrigatórios.",
        }), 400

    load = get_server_load()
    bandwidth_mbps = get_client_bandwidth_mbps()

    is_valid, err_reason, user = validate_user_and_movie(user_id, movie_id)
    if not is_valid:
        # 403 para conta/assinatura sem permissão; 404 para usuário ou filme inexistente.
        status_code = 403 if err_reason == "subscription_inactive" else 404
        return jsonify({
            "authorized": False,
            "reason": err_reason,
            "server_load": load,
        }), status_code

    resolution, decision_reason = decide_resolution(
        max_plan=user["max_plan"],
        bandwidth_mbps=bandwidth_mbps,
        load=load,
    )

    # Mede o tempo de processamento interno da rota em milissegundos.
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    return jsonify({
        "authorized": True,
        "user_id": user_id,
        "movie_id": movie_id,
        "resolution": resolution,
        "reason": decision_reason,
        "telemetry": {
            "bandwidth_mbps": bandwidth_mbps,
            "server_load": load,
            "processing_time_ms": elapsed_ms,
        },
    }), 200


if __name__ == "__main__":
    # Executa o servidor local em modo de desenvolvimento na porta 5000.
    app.run(debug=True, port=5000)

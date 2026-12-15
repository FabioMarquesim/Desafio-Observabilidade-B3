
# Desafio Técnico - Observabilidade B3 | Blockbuster Premiere Rush

Solução desenvolvida para o **Cenário 2 (Blockbuster Premiere Rush)**: uma API de autorização de streaming projetada para suportar picos simultâneos de acesso com **degradação graciosa** e **telemetria completa (Métricas, Logs e Traces)** utilizando OpenTelemetry e a stack Grafana LGTM.

---

## Arquitetura e Tecnologias

* **API (`premiere-rush-api`):** Desenvolvida em **Python + FastAPI**, simulando latência de rede externa, degradação graciosa de qualidade (`4K`, `1080p`, `720p`) e tratamento de falhas (`HTTP 503`).
* **Instrumentação (`OpenTelemetry` + `Prometheus Client`):**
  * **Métricas RED:** Expostas no formato Prometheus em `/metrics` e enviadas via OTLP (`api_http_requests_total` e `api_http_request_duration_seconds`).
  * **Logs Estruturados (JSON):** Emitidos no console e enviados ao Loki contendo `trace_id` e `span_id` ativos para correlação ponta a ponta.
  * **Traces Distribuídos:** Exportados via OTLP HTTP para o Tempo (`validate_user_and_bandwidth`).
* **Observabilidade (`grafana/otel-lgtm`):** Stack integrada executando OpenTelemetry Collector, Prometheus, Loki, Tempo e Grafana.
* **Teste de Carga (`grafana/k6`):** Execução automatizada com 50 usuários virtuais simultâneos por 5 minutos contra o endpoint principal.

---

## Pré-requisitos

* **Podman** com **Podman Compose** (com máquina virtual iniciada via `podman machine start`) **ou** **Docker** com **Docker Compose** instalados.

---

## Como Executar o Projeto

### 1. Subir todos os serviços
Na raiz do repositório, execute o comando correspondente ao seu ambiente para construir a imagem da API e iniciar toda a stack:

**Com Podman:**
```bash
podman compose up --build -d
```

**Com Docker:**
```bash
docker compose up --build -d
```

### 2. Verificar se os containers estão em execução

**Com Podman:**
```bash
podman ps
```

**Com Docker:**
```bash
docker compose ps
```

Os três serviços (`otel-lgtm`, `premiere-rush-api` e `k6-load-test`) devem aparecer com status `Up`.

---

## Como Testar e Validar a Telemetria

### 1. Testar o endpoint da API
```bash
curl "http://localhost:8080/stream/authorize?user_id=usr_99823&movie_id=mov_dune_part2"
```
**Retorno esperado:** JSON com status `200` contendo `resolution` (`4K`, `1080p` ou `720p`) e `drm_token`, ou status `503` simulando indisponibilidade controlada do serviço externo.

### 2. Validar as métricas RED (Prometheus)
Acesse `http://localhost:8080/metrics` no navegador ou execute no terminal:
```bash
curl http://localhost:8080/metrics | grep http_requests_total
```

### 3. Validar os logs estruturados em JSON com `trace_id`

**Com Podman:**
```bash
podman logs premiere-rush-api --tail 5
```

**Com Docker:**
```bash
docker logs premiere-rush-api --tail 5
```

---

## Como Visualizar o Dashboard no Grafana

O arquivo `dashboard.json` na raiz deste repositório contém os 3 painéis obrigatórios (**RPS**, **Taxa de Erros (%)** e **Latência p95**).

1. Acesse o Grafana em `http://localhost:3000`
   * **Usuário:** `admin`
   * **Senha:** `admin`
2. No menu lateral esquerdo, acesse **Dashboards**.
3. No canto superior direito, clique em **New** -> **Import**.
4. Clique em **Upload dashboard JSON file** e selecione o arquivo `dashboard.json` localizado na raiz deste projeto.
5. Selecione o Data Source **Prometheus** e clique em **Import**.

---

## Como Encerrar o Ambiente

Para parar e remover os containers criados:

**Com Podman:**
```bash
podman compose down
```

**Com Docker:**
```bash
docker compose down
```


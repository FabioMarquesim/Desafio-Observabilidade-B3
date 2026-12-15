# 🏆 Desafio Técnico - Observabilidade B3 (Blockbuster Premiere Rush)

Solução desenvolvida para o **Cenário 2 — Blockbuster Premiere Rush**, simulando um serviço crítico de autorização de streaming capaz de suportar picos simultâneos de acesso com degradação graciosa de qualidade (`4K`, `1080p`, `720p`) e resiliência a falhas externas (HTTP `503` controlado), totalmente instrumentado com **OpenTelemetry**.

---

## 🏗️ Arquitetura da Solução

* **API (`premiere-rush-api`):** Desenvolvida em **Python + FastAPI**, instrumentada com **OpenTelemetry SDK** (Traces, Métricas e Logs) e **`prometheus-client`** (expondo métricas RED na rota `/metrics`).
* **Stack de Observabilidade (`grafana/otel-lgtm`):** Container all-in-one executando **OpenTelemetry Collector**, **Prometheus** (métricas), **Tempo** (traces distribuídos), **Loki** (logs) e **Grafana** (visualização).
* **Gerador de Carga (`grafana/k6`):** Executa testes automatizados com 50 usuários virtuais simultâneos contra o endpoint `/stream/authorize` para gerar tráfego contínuo e validar resiliência.

---

## 🚀 Como Executar o Projeto

### Pré-requisitos
* **Docker** com **Docker Compose** (ou **Podman** com **Podman Compose**) instalados.

### 1. Subir toda a stack com um único comando
Na raiz do projeto, execute:

```bash
docker compose up --build -d
```
*(Caso utilize Podman, execute `podman compose up --build -d`).*

### 2. Validar os serviços em execução
```bash
docker compose ps
```

---

## 🔍 Endpoints e Ferramentas Disponíveis

| Serviço | URL / Comando | Descrição |
| :--- | :--- | :--- |
| **API - Autorização de Stream** | `http://localhost:8080/stream/authorize?user_id=usr_99823&movie_id=mov_dune_part2` | Endpoint principal com degradação graciosa e simulação de falhas (503) |
| **Métricas Prometheus** | `http://localhost:8080/metrics` | Exposição das métricas RED (`http_requests_total` e `http_request_duration_seconds`) |
| **Grafana** | `http://localhost:3000` | Visualização de métricas, traces e logs (**Login:** `admin` / **Senha:** `admin`) |
| **Logs Estruturados (JSON)** | `docker logs premiere-rush-api --tail 10` | Logs em formato JSON com injeção automática de `trace_id` e `span_id` |

---

## 📊 Como Importar e Visualizar o Dashboard no Grafana

O arquivo **`dashboard.json`** na raiz deste repositório contém o dashboard pré-configurado com as métricas RED obrigatórias (**RPS**, **Taxa de Erros (%)** e **Latência p95**):

1. Acesse o Grafana em **`http://localhost:3000`** (usuário `admin` / senha `admin`).
2. No menu lateral esquerdo, clique em **Dashboards**.
3. No canto superior direito, clique no botão azul **New** -> **Import**.
4. Clique em **Upload dashboard JSON file** e selecione o arquivo **`dashboard.json`** localizado na raiz deste projeto.
5. Selecione o Data Source **Prometheus** e clique em **Import**.

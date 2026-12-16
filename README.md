# Mainstage Live Sync

API de sincronização musical desenvolvida com FastAPI, instrumentada com OpenTelemetry e integrada à stack Grafana LGTM.

O projeto simula a integração de um sistema de transmissão de festivais com um serviço externo de informações musicais. A partir do artista e do título de uma faixa, a API determina o BPM, o nível de energia e o efeito visual recomendado para o palco.

A solução permite acompanhar o comportamento da aplicação em condições normais, cenários de lentidão e indisponibilidade da dependência simulada.

![Dashboard de observabilidade](docs/images/dashboard.png)

## Tecnologias

| Tecnologia | Finalidade |
|---|---|
| Python e FastAPI | Desenvolvimento da API |
| Docker e Docker Compose | Containerização e orquestração |
| OpenTelemetry | Instrumentação e exportação de telemetria |
| Prometheus | Coleta e armazenamento de métricas |
| Grafana | Visualização e investigação |
| Loki | Centralização de logs |
| Tempo | Armazenamento e consulta de traces |
| Grafana k6 | Testes de carga |
| Pytest | Testes automatizados |

## Arquitetura

```mermaid
flowchart LR
    Client[Cliente HTTP] --> API
    K6[Grafana k6] --> API

    subgraph APIContainer[Container da API]
        API[FastAPI]
        Music[Serviço musical simulado]
        Metrics[Endpoint /metrics]
        OTEL[OpenTelemetry SDK]

        API --> Music
        API --> Metrics
        API --> OTEL
    end

    subgraph LGTM[Grafana OTEL LGTM]
        Collector[OpenTelemetry Collector]
        Prometheus[Prometheus]
        Loki[Loki]
        Tempo[Tempo]
        Grafana[Grafana]

        Collector -->|Logs| Loki
        Collector -->|Traces| Tempo

        Grafana --> Prometheus
        Grafana --> Loki
        Grafana --> Tempo
    end

    OTEL -->|OTLP HTTP| Collector
    Prometheus -->|Scrape| Metrics
```

O Prometheus coleta as métricas pelo endpoint `/metrics` a cada cinco segundos.

Os logs e traces são enviados pelo OpenTelemetry SDK ao Collector através do protocolo OTLP HTTP, utilizando a rede interna do Docker Compose.

O Grafana reúne os dados das três fontes para análise e diagnóstico.

## Pré-requisitos

- Docker Engine ou Docker Desktop
- Docker Compose com suporte a profiles e healthchecks
- Git
- Portas 8080 e 3000 disponíveis

A execução em containers dispensa a instalação local do Python.

## Como executar

Clone o repositório e acesse o diretório do projeto.

```bash
git clone https://github.com/JonasLewiS/Desafio-Observabilidade-B3.git
cd Desafio-Observabilidade-B3
```

### Execução completa com teste de carga

```bash
docker compose --profile load up -d --build
```

Esse comando inicia a API, a stack de observabilidade e o teste de carga. O k6 aguarda os serviços ficarem saudáveis antes de iniciar as requisições.

Acompanhe o teste pelo terminal.

```bash
docker compose logs -f k6
```

### Execução sem teste de carga

```bash
docker compose up -d --build --wait
```

Verifique o estado dos serviços.

```bash
docker compose ps
```

## Acessos

| Serviço | Endereço |
|---|---|
| API | http://localhost:8080 |
| Documentação Swagger | http://localhost:8080/docs |
| Healthcheck | http://localhost:8080/health |
| Métricas | http://localhost:8080/metrics |
| Grafana | http://localhost:3000 |
| Dashboard Mainstage | [Abrir dashboard](http://localhost:3000/d/mainstage-red) |

O dashboard é provisionado automaticamente durante a inicialização do Grafana.

Na configuração local utilizada, o acesso anônimo está habilitado. Caso seja solicitado login, as credenciais padrão da imagem são `admin` e `admin`.

## Endpoints da API

### Consultar uma faixa

```http
GET /live-sync/track?artist=Foo%20Fighters&title=Everlong
```

Exemplo de requisição:

```bash
curl -i "http://localhost:8080/live-sync/track?artist=Foo%20Fighters&title=Everlong"
```

Exemplo de resposta HTTP 200:

```json
{
  "track": "Everlong",
  "artist": "Foo Fighters",
  "bpm": 158,
  "energy_level": "High",
  "visual_preset": "strobes_and_lasers",
  "sync_delay_ms": 13
}
```

O campo `sync_delay_ms` representa o tempo medido durante o processamento e pode variar entre requisições.

### Verificar a saúde da aplicação

```bash
curl http://localhost:8080/health
```

```json
{
  "status": "ok"
}
```

### Consultar métricas

```bash
curl http://localhost:8080/metrics
```

### Códigos de resposta

| Código | Comportamento |
|---|---|
| 200 | Requisição processada com sucesso |
| 422 | Parâmetros ausentes ou inválidos |
| 503 | Serviço musical simulado indisponível |

## Observabilidade

### Métricas RED

A aplicação utiliza a metodologia RED para acompanhar o comportamento das requisições HTTP.

| Indicador | Métrica |
|---|---|
| Rate | `mainstage_http_requests_total` |
| Errors | `mainstage_http_requests_total` filtrada por status 5xx |
| Duration | `mainstage_http_request_duration_seconds` |

O contador registra as requisições por método, rota e código HTTP.

O histograma registra a distribuição dos tempos de processamento, permitindo calcular a latência média e o percentil 95.

Os parâmetros de artista e título da música não são utilizados como labels das métricas, evitando o crescimento da cardinalidade causado por valores arbitrários.

### Dashboard Grafana

O dashboard Mainstage Live Sync possui dez painéis.

- Estado da coleta de métricas da API
- Tráfego atual
- Percentual de erros HTTP 5xx
- Latência P95 atual
- Histórico de requisições por segundo
- Histórico da taxa de erros
- Histórico da latência P95
- Tráfego por código HTTP
- Latência média
- Logs recentes da aplicação

As consultas utilizam uma janela móvel de um minuto.

Quando não há requisições recentes, os indicadores de latência e percentual de erros apresentam `Sem dados`.

O arquivo [dashboard.json](dashboard.json) foi exportado pela API do Grafana e está versionado na raiz do projeto.

O provisionamento automático é definido em [observability/mainstage.yaml](observability/mainstage.yaml).

### Logs estruturados

Os logs da aplicação são emitidos em formato JSON e enviados ao Loki.

Cada registro de requisição inclui informações como método HTTP, rota, código de resposta, duração, `trace_id` e `span_id`.

Exemplo de log de indisponibilidade observado durante os testes:

```json
{
  "timestamp": "2026-12-16T02:03:02.379932+00:00",
  "level": "ERROR",
  "service": "mainstage-api",
  "message": "Request failed",
  "method": "GET",
  "route": "/live-sync/track",
  "status_code": 503,
  "duration_ms": 4.4,
  "trace_id": "9dfb4cd8a979acb27360d9f1edbbb1ab",
  "span_id": "ed576ed4ee470a03"
}
```

Para consultar os logs, acesse **Grafana → Explore → Loki**.

Todos os registros da aplicação:

```logql
{service_name="mainstage-api"} | json
```

Somente registros de erro:

```logql
{service_name="mainstage-api"} | json | level="ERROR"
```

### Tracing e correlação

A instrumentação do FastAPI registra as requisições HTTP. Spans adicionais permitem identificar o tempo consumido pelas operações internas do serviço musical.

| Span | Operação |
|---|---|
| `GET /live-sync/track` | Processamento da requisição HTTP |
| `music_service.get_track_bpm` | Consulta dos dados musicais |
| `music_service.get_stage_settings` | Definição das configurações de palco |

Para consultar os traces, acesse **Grafana → Explore → Tempo → TraceQL**.

Traces da aplicação:

```traceql
{ resource.service.name = "mainstage-api" }
```

Operações com duração superior a 400 ms:

```traceql
{ resource.service.name = "mainstage-api" && duration > 400ms }
```

Traces com erros:

```traceql
{ resource.service.name = "mainstage-api" && status = error }
```

O `trace_id` presente nos logs permite localizar a mesma requisição no Tempo e investigar qual operação apresentou falha ou latência elevada.

## Simulação de cenários

A variável de ambiente `MUSIC_SERVICE_MODE` controla o comportamento da dependência musical simulada.

| Modo | Comportamento | HTTP esperado |
|---|---|---|
| `normal` | Processamento padrão | 200 |
| `slow` | Latência simulada de 500 ms | 200 |
| `failure` | Indisponibilidade da dependência | 503 |

Os comandos abaixo utilizam a sintaxe do Bash, disponível em Linux e WSL.

### Funcionamento normal

```bash
MUSIC_SERVICE_MODE=normal docker compose up -d --force-recreate --wait api
```

![Dashboard em funcionamento normal](docs/images/dashboard-normal.png)

[Visualizar trace de sucesso](docs/images/trace-normal.png)

### Lentidão da dependência

```bash
MUSIC_SERVICE_MODE=slow docker compose up -d --force-recreate --wait api
```

Nesse cenário, a aplicação continua respondendo com HTTP 200, enquanto a latência aumenta.

O trace permite localizar a espera na operação `music_service.get_track_bpm`.

![Dashboard durante lentidão](docs/images/dashboard-slow.png)

[Visualizar trace com lentidão](docs/images/trace-slow.png)

### Indisponibilidade da dependência

```bash
MUSIC_SERVICE_MODE=failure docker compose up -d --force-recreate --wait api
```

A aplicação trata a exceção do serviço musical e retorna HTTP 503.

```json
{
  "detail": "Music service unavailable"
}
```

O processo da aplicação permanece ativo e o endpoint `/health` continua disponível.

![Dashboard durante indisponibilidade](docs/images/dashboard-failure.png)

[Visualizar trace com erro](docs/images/trace-error.png)

### Recuperação

Restaure o modo normal após os testes.

```bash
MUSIC_SERVICE_MODE=normal docker compose up -d --force-recreate --wait api
```

Verifique novamente o endpoint musical e acompanhe a redução da taxa de erros no dashboard.

## Testes de carga

O script [load.js](load.js) utiliza a imagem oficial do Grafana k6.

| Parâmetro | Configuração padrão |
|---|---|
| Usuários virtuais | 50 |
| Duração | 5 minutos |
| Intervalo entre iterações | 100 ms |
| Método | GET |
| Endpoint | `/live-sync/track` |

Para executar o teste sob demanda:

```bash
docker compose run --rm k6
```

Para testar individualmente os cenários de lentidão e falha, com os serviços já em execução:

```bash
docker compose run --rm --no-deps k6 run \
  --vus 10 \
  --duration 90s \
  /scripts/load.js
```

No modo `failure`, as falhas no check de HTTP 200 do k6 são esperadas devido à simulação de respostas HTTP 503.

### Resultados observados

Resultados de uma execução local em modo normal com 50 usuários virtuais durante cinco minutos.

| Indicador | Resultado |
|---|---:|
| Requisições totais | 68.917 |
| Requisições por segundo | 229,63 |
| Respostas HTTP 200 | 100% |
| Falhas HTTP | 0% |
| Latência média | 116,95 ms |
| Latência P90 | 218,52 ms |
| Latência P95 | 291,01 ms |
| Latência máxima | 677,53 ms |
| Iterações interrompidas | 0 |

Os resultados dependem dos recursos disponíveis no ambiente de execução.

O k6 mede a duração das requisições pelo lado do cliente. O dashboard calcula a latência a partir do histograma instrumentado na aplicação. Diferenças entre percentis podem ocorrer devido ao ponto de medição, às janelas de tempo e à interpolação dos buckets.

## Testes automatizados

Para executar os testes localmente, utilize Python 3.14 e um ambiente virtual.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

Os testes cobrem:

- Healthcheck da aplicação
- Consultas de diferentes faixas musicais
- Validação dos parâmetros obrigatórios
- Indisponibilidade do serviço musical
- Simulação de lentidão
- Recuperação após falha

## Decisões técnicas

- **FastAPI** — suporte a operações assíncronas, validação de parâmetros e documentação automática.
- **Grafana LGTM** — integração local de métricas, logs e traces em uma única imagem.
- **OpenTelemetry** — instrumentação padronizada e correlação entre operações e logs.
- **Prometheus** — coleta periódica de métricas pelo endpoint `/metrics`.
- **Provisionamento do Grafana** — reprodução do dashboard sem configuração manual.
- **Docker Compose profiles** — execução opcional dos testes de carga durante o desenvolvimento.
- **HTTP 503** — sinalização explícita da indisponibilidade da dependência musical.
- **Healthcheck independente** — verificação da disponibilidade do processo da API mesmo durante falhas da dependência simulada.

A configuração foi desenvolvida para execução local. As portas publicadas estão vinculadas à interface de loopback e a stack utiliza configurações destinadas a desenvolvimento e demonstração.

## Diagnóstico

Verificar os containers:

```bash
docker compose ps
```

Consultar os logs da aplicação:

```bash
docker compose logs --tail 50 api
```

Consultar os logs da stack de observabilidade:

```bash
docker compose logs --tail 50 observability
```

Acompanhar o consumo de recursos:

```bash
docker stats
```

Verificar a coleta da API pelo Prometheus no Grafana Explore:

```promql
up{job="mainstage-api"}
```

O valor `1` indica que a última coleta foi bem-sucedida. A disponibilidade da funcionalidade musical pode ser investigada através dos códigos HTTP, logs e traces.

## Encerrar o ambiente

Para interromper os serviços mantendo os containers:

```bash
docker compose stop
```

Para remover os containers e a rede do projeto:

```bash
docker compose --profile load down
```

O histórico de telemetria pode ser perdido ao recriar os containers. O dashboard permanece disponível no repositório e é provisionado novamente na inicialização.
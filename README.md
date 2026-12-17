# Blockbuster Premiere Rush — Observabilidade

Projeto demonstrativo de uma API de autorização de streaming instrumentada com métricas, logs e traces. A aplicação simula latência e falhas em uma validação externa para demonstrar degradação de qualidade e observabilidade durante um teste de carga.

## O que o projeto demonstra

- API HTTP construída com Python e FastAPI.
- Métricas RED, contador dedicado de respostas HTTP 5xx e requisições em andamento, expostos em `/metrics` e exportados via OpenTelemetry Protocol (OTLP).
- Logs estruturados enviados ao console e exportados via OTLP, com dados de correlação de trace e span.
- Traces distribuídos exportados via OTLP para Tempo.
- Stack de observabilidade Grafana LGTM: Grafana, Loki, Grafana Tempo, Prometheus e OpenTelemetry Collector.
- Teste de carga com k6: 50 usuários virtuais por 5 minutos.
- Dashboard Grafana provisionado automaticamente, organizado pelas quatro Golden Signals.
- Alertas Grafana para taxa de erros 5xx e latência p95 elevadas.

O serviço é uma simulação para demonstração; o token DRM retornado não é uma credencial real e não deve ser usado para autorização de produção.

## Pré-requisitos

É necessário ter **Podman com Podman Compose** ou **Docker com Docker Compose** instalado e em execução.

No macOS, o Podman precisa de uma máquina virtual ativa. Inicie-a antes de subir o projeto:

```bash
podman machine start
```

Os comandos abaixo devem ser executados no diretório deste projeto, onde está o arquivo `docker-compose.yml`:

```bash
cd Desafio-Observabilidade-B3
```

## Iniciar o ambiente

Suba os serviços em segundo plano; o comando também constrói a imagem da API:

**Podman**

```bash
podman compose up --build -d
```

**Docker**

```bash
docker compose up --build -d
```

O Compose inicia a stack LGTM e a API. O teste k6 aguarda a API ficar saudável, executa por aproximadamente 5 minutos e encerra. Ele considera válidos os status `200` e `503` (falha externa simulada) e falha se houver outro status ou se as verificações não passarem. É esperado que o container `k6-load-test` apareça como finalizado com código `0`, enquanto a API e `otel-lgtm` continuam ativos.

Confira o estado dos containers:

```bash
podman compose ps
```

ou:

```bash
docker compose ps
```

Para acompanhar a execução do teste:

```bash
podman logs -f k6-load-test
```

ou:

```bash
docker compose logs -f k6-load-test
```

Saia do acompanhamento com `Ctrl+C`; isso não encerra os serviços.

## Endereços dos serviços

| Serviço | Endereço | Uso |
|---|---|---|
| API | http://localhost:8080 | Endpoint de autorização |
| Métricas da API | http://localhost:8080/metrics | Métricas no formato Prometheus |
| Grafana | http://localhost:3000 | Dashboards e Explore |
| OTLP HTTP | `localhost:4318` | Recepção de telemetria |
| OTLP gRPC | `localhost:4317` | Recepção de telemetria |

No ambiente local padrão, o Grafana usa `admin` como usuário e senha inicial. Essas credenciais são apenas para a stack local de demonstração; não as reutilize em ambientes compartilhados ou de produção.

## API

O endpoint principal é:

```text
GET /stream/authorize
```

Exemplo de chamada:

```bash
curl -i "http://localhost:8080/stream/authorize?user_id=usr_99823&movie_id=mov_dune_part2"
```

Os parâmetros `user_id` e `movie_id` são opcionais e possuem valores padrão. Uma resposta bem-sucedida (`200`) inclui `authorized`, `resolution`, `drm_token` simulado e `server_region`. A resolução varia entre `4K`, `1080p` e `720p`, de acordo com a latência simulada. Em aproximadamente 10% das chamadas, a API simula uma falha externa e retorna `503`.

O endpoint `/metrics` expõe as métricas locais da aplicação. Não é necessário chamá-lo manualmente para iniciar o teste de carga.

## Verificar métricas, logs e traces no Grafana

Abra http://localhost:3000 e selecione **Explore**. As fontes de dados Prometheus, Loki e Tempo são fornecidas pela stack LGTM.

### Métricas — Prometheus

Selecione **Prometheus** e execute:

```promql
sum(rate(api_http_requests_total[1m])) by (status_code)
```

Para consultar a taxa de erros HTTP 5xx:

```promql
100 * sum(rate(api_http_requests_total{status_code=~"5.."}[1m]))
/ sum(rate(api_http_requests_total[1m]))
```

Para consultar a latência p95:

```promql
histogram_quantile(
  0.95,
  sum(rate(api_http_request_duration_seconds_bucket{status_code!~"5.."}[1m])) by (le)
)
```

Para consultar a quantidade de erros 5xx nos últimos cinco minutos:

```promql
sum(increase(api_http_errors_total[5m]))
```

Para consultar requisições que estão sendo processadas:

```promql
sum(api_http_requests_in_progress)
```

Também é possível verificar localmente as métricas Prometheus da API:

```bash
curl -s "http://localhost:8080/metrics" | grep -E "http_requests_total|http_errors_total|http_requests_in_progress|http_request_duration_seconds"
```

### Logs — Loki

Selecione **Loki** e consulte os logs do serviço:

```logql
{service_name="premiere-rush-api"}
```

Para filtrar as falhas simuladas:

```logql
{service_name="premiere-rush-api"} |= "Falha"
```

Os logs da aplicação também podem ser consultados no terminal:

```bash
podman logs --tail 20 premiere-rush-api
```

ou:

```bash
docker logs --tail 20 premiere-rush-api
```

### Traces — Tempo

Selecione **Tempo**, use a busca de traces e filtre pelo serviço `premiere-rush-api`. Faça uma chamada ao endpoint de autorização para gerar um trace recente. A instrumentação FastAPI registra a requisição HTTP e a aplicação cria o span `validate_user_and_bandwidth` durante a validação simulada.

Os dados podem levar alguns segundos para aparecer após uma chamada. O teste k6 também gera tráfego e telemetria durante sua execução.

## Golden Signals e dashboard

As quatro Golden Signals são um conjunto recomendado pelo Google SRE para monitorar serviços voltados a usuários:

- **Latência:** tempo para atender às requisições. O dashboard mostra p95 de respostas bem-sucedidas e de respostas 5xx separadamente.
- **Tráfego:** demanda sobre o serviço, representada por requisições por segundo.
- **Erros:** proporção e contagem de respostas HTTP 5xx.
- **Saturação:** o quanto o serviço está ocupado. Como esta demonstração não coleta CPU ou memória do container, usa requisições em andamento como indicador de carga da aplicação; não é uma medida direta de utilização de recursos.

O arquivo [`dashboard.json`](./dashboard.json) é provisionado automaticamente pelo Grafana via [`grafana/dashboards.yaml`](./grafana/dashboards.yaml) e contém cartões de resumo, séries temporais e comparativo de latência. Acesse http://localhost:3000, abra **Dashboards** e selecione **Blockbuster Premiere Rush - Observabilidade**. Se os painéis estiverem vazios, gere tráfego e ajuste o intervalo de tempo.

As regras em [`grafana/alerts.yaml`](./grafana/alerts.yaml) disparam quando a taxa de respostas 5xx ultrapassa 5% por um minuto ou quando o p95 de latência ultrapassa 500 ms por um minuto. O erro simulado de aproximadamente 10% pode ativar o primeiro alerta durante o teste. As regras aparecem em **Alerting** no Grafana; notificações externas (por exemplo, e-mail ou Slack) exigem configurar um contact point.

O dashboard e as regras são provisionados a partir de arquivos e não devem ser editados pela interface para mudanças permanentes. Edite os arquivos JSON/YAML no projeto; ao alterar volumes ou regras de provisionamento, recrie o serviço Grafana com `podman compose up -d --force-recreate otel-lgtm` (ou `docker compose up -d --force-recreate otel-lgtm`).

Referência: [Google SRE Book — Monitoring Distributed Systems, The Four Golden Signals](https://sre.google/sre-book/monitoring-distributed-systems/#xref_monitoring_golden-signals).

## Encerrar o ambiente

Para parar e remover os containers e a rede criados pelo Compose:

**Podman**

```bash
podman compose down
```

**Docker**

```bash
docker compose down
```

Esse comando não remove as imagens baixadas nem apaga arquivos do projeto.

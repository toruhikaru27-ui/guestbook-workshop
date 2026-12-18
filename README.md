# Гостевая книга

Гостевая книга на FastAPI хранит сообщения в PostgreSQL. Для запуска нужны Docker и Docker Compose v2.

## Запуск

Выполните из корня репозитория.

```bash
cp .env.example .env
```

Задайте в `.env` отдельные случайные значения для `POSTGRES_PASSWORD`, `GRAFANA_ADMIN_PASSWORD` и `ALERT_WEBHOOK_TOKEN`. Для каждого значения можно использовать `openssl rand -hex 24`. Файл `.env` исключён из Git и контекста сборки Docker.

```bash
docker compose up --build -d --wait
```

По умолчанию API доступен на `http://localhost:3000`, а Swagger UI — на `http://localhost:3000/docs`. Порт приложения задаётся переменной `APP_PORT`. Приложение ждёт готовности PostgreSQL по healthcheck. Compose хранит данные базы в томе `postgres_data`.

## API

| Метод и путь | Назначение |
| --- | --- |
| `GET /` | Приветствие |
| `GET /health` | Liveness процесса |
| `GET /ready` | Readiness PostgreSQL. При недоступности возвращает 503 |
| `GET /metrics` | Счётчик запросов и гистограмма задержек Prometheus |
| `GET /version` | Версия запущенного образа |
| `GET /messages` | Сообщения, начиная с новых |
| `POST /messages` | Добавление сообщения с полями `author` и `text` |

## Приёмочная проверка

Если вы меняли `APP_PORT`, подставьте его в адрес.

```bash
url=http://localhost:3000
curl -fsS "$url/health"
curl -fsS -X POST "$url/messages" \
  -H 'Content-Type: application/json' \
  -d '{"author":"Workshop","text":"Persistence check"}'
curl -fsS "$url/messages"

docker compose down
docker compose up -d --wait
curl -fsS "$url/messages"
```

Сообщение `Persistence check` должно присутствовать в обоих ответах `GET /messages`. Обычный `docker compose down` сохраняет том базы. Команда `docker compose down -v` удаляет том вместе с сообщениями.

## Зависимости

Версия Python закреплена в `.python-version`. Команда `uv sync --locked` устанавливает зависимости из `uv.lock`. Docker устанавливает их отдельным слоем перед копированием кода приложения.

Исходный проект — [hexlet-education-track/guestbook-workshop](https://github.com/hexlet-education-track/guestbook-workshop).

## CI и релизы

GitHub Actions запускает Ruff и pytest с PostgreSQL на каждый push и pull request. После успешной проверки push в `main` публикует образ `:latest` в GHCR. Тег вида `v0.1.1` публикует образ с той же версией. Тег должен указывать на коммит из `main` и совпадать с версией в `pyproject.toml`.

- [Запуски GitHub Actions](https://github.com/toruhikaru27-ui/guestbook-workshop/actions)
- [Пакет GHCR](https://github.com/toruhikaru27-ui/guestbook-workshop/pkgs/container/guestbook-workshop)
- [Релизы на GitHub](https://github.com/toruhikaru27-ui/guestbook-workshop/releases)
- [Успешный выкат и откат v0.2.0](https://github.com/toruhikaru27-ui/guestbook-workshop/actions/runs/50274577614)
- [История версий](CHANGELOG.md)
- [Выкат, диагностика и откат](RUNBOOK.md)


## Workshop по наблюдаемости

`docker compose up --build -d --wait` запускает приложение, PostgreSQL, Prometheus, Grafana и Alertmanager. Интерфейсы мониторинга по умолчанию слушают только localhost.

| Интерфейс | Адрес |
| --- | --- |
| Prometheus: target `guestbook` | http://localhost:9090/targets |
| Prometheus: состояния правил | http://localhost:9090/alerts |
| Grafana: дашборд Guestbook RED | http://localhost:3001/d/guestbook-red |
| Alertmanager | http://localhost:9093 |

В Grafana используйте логин `admin` и пароль `GRAFANA_ADMIN_PASSWORD`. Provisioning автоматически подключает Prometheus и создаёт три панели: запросы в секунду, ошибки 5xx в секунду и задержка p95. RED-метрики используют шаблоны маршрутов без параметров. Служебные запросы к healthcheck, readiness, метрикам и вебхуку логируются, но исключаются из RED.

### Проверка остановки PostgreSQL

```bash
url=http://localhost:3000
curl -i "$url/health"
curl -i "$url/ready"
docker compose stop db
curl -i "$url/health"
curl -i "$url/ready"
docker compose up -d --wait db
curl -i "$url/ready"
```

При остановленной базе ожидаются `200` у `/health` и `503` у `/ready`. После старта базы `/ready` снова должен вернуть `200`.

### Проверка алерта нагрузкой

Запустите один из вариантов в отдельном терминале. Docker-вариант использует внутренний адрес приложения.

```bash
k6 run load-test.js
# Или через Compose
docker compose run --rm k6
```

Сценарий делает 25 GET-запросов в секунду в течение 40 секунд. Правило `GuestbookHighRequestRate` переходит в `firing`, когда скорость превышает 8 запросов в секунду в течение 10 секунд. Проверьте алерт в Prometheus и доставку в JSON-логе:

```bash
docker compose logs -f app | grep --line-buffered alert_received
```

В логе появится событие `alert_received` со статусом `firing`, а после спада нагрузки — со статусом `resolved`. Вебхук проверяет Bearer-токен из локального `.env`, затем пишет только имя алерта и статусы. Заголовки, пароли и тела обычных запросов в журналы не попадают.

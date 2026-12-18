# Гостевая книга

Гостевая книга на FastAPI хранит сообщения в PostgreSQL. Для запуска нужны Docker и Docker Compose v2.

## Запуск

Выполните из корня репозитория.

```bash
cp .env.example .env
```

Задайте собственный пароль в `.env` в переменной `POSTGRES_PASSWORD`. Файл `.env` исключён из Git и контекста сборки Docker.

```bash
docker compose up --build -d --wait
```

По умолчанию API доступен на `http://localhost:3000`, а Swagger UI — на `http://localhost:3000/docs`. Порт приложения задаётся переменной `APP_PORT`. Приложение ждёт готовности PostgreSQL по healthcheck. Compose хранит данные базы в томе `postgres_data`.

## API

| Метод и путь | Назначение |
| --- | --- |
| `GET /` | Приветствие |
| `GET /health` | Проверка состояния приложения |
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

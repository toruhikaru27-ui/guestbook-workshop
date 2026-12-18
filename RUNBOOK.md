# Эксплуатация гостевой книги

## Выкат образа

Из корня репозитория подготовьте `.env` по [инструкции в README](README.md). Для приватного пакета выполните `docker login ghcr.io -u <ваш-логин>` с учётными данными, у которых есть право чтения пакета. Для выката и отката используйте один каталог и то же имя проекта Compose, чтобы приложение подключалось к тому же тому PostgreSQL.

```bash
export GUESTBOOK_IMAGE=ghcr.io/toruhikaru27-ui/guestbook-workshop:v0.2.0
docker compose -f compose.yaml -f compose.release.yaml pull app
docker compose -f compose.yaml -f compose.release.yaml up -d --wait --no-build app
curl -fsS http://localhost:3000/health
curl -fsS http://localhost:3000/version
curl -fsS http://localhost:3000/messages
```

При другом `APP_PORT` подставьте его в адрес. Перед обновлением зафиксируйте текущий тег по `/version` и сохраните резервную копию базы.

```bash
umask 077
docker compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > guestbook-backup.dump
```

## Ошибка запуска или обновления

```bash
docker compose -f compose.yaml -f compose.release.yaml ps -a
docker compose -f compose.yaml -f compose.release.yaml logs --tail=80 app db
```

- При ошибке загрузки образа проверьте наличие тега в Packages и доступ к приватному пакету.
- При сбое подключения к PostgreSQL проверьте healthcheck и совпадение настроек с исходной инициализацией тома. Смена пароля в `.env` сама по себе не меняет пароль роли в существующей базе.
- При нездоровом приложении сразу примените предыдущий рабочий тег и проверьте `/health`, `/version` и чтение известного сообщения.

## Откат

Повторите выкат с предыдущим тегом в `GUESTBOOK_IMAGE`. Compose пересоздаст контейнер приложения, сохранив контейнер базы и том. Не выполняйте `down -v` при выкате или откате. Одноконтейнерное приложение может быть кратко недоступно при пересоздании.

## Демонстрация для защиты

Для отдельного стенда задайте другое имя проекта и порт. Сценарий поднимет `v0.1.1`, запишет сообщение, обновит сервис до `v0.2.0`, запишет второе сообщение и вернёт приложение на `v0.1.1`. Он проверит версию, здоровье и сохранность обоих сообщений.

```bash
export COMPOSE_PROJECT_NAME=guestbook-demo APP_PORT=3001
python scripts/verify-rollout.py \
  ghcr.io/toruhikaru27-ui/guestbook-workshop:v0.1.1 \
  ghcr.io/toruhikaru27-ui/guestbook-workshop:v0.2.0 \
  --url http://127.0.0.1:3001
```

В `v0.2.0` приложение добавляет nullable-колонку `created_at` и затем задаёт значение по умолчанию для новых строк. Две операции выполняются в одной транзакции. Старые строки сохраняют `NULL`, а `v0.1.1` читает и записывает только именованные поля `author` и `text`. Поэтому при откате достаточно поменять образ приложения. Новая колонка остаётся в PostgreSQL, сообщения обеих версий сохраняются.

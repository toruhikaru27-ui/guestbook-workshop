import asyncio
import secrets
from contextlib import asynccontextmanager
from typing import Literal

import psycopg
from fastapi import FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from config import settings
from observability import logger, observe_request

GREETING = "Добро пожаловать в гостевую книгу!"


def database_options():
    return {
        "host": settings.db_host,
        "port": settings.db_port,
        "dbname": settings.postgres_db,
        "user": settings.postgres_user,
        "password": settings.postgres_password.get_secret_value(),
        "connect_timeout": settings.db_connect_timeout,
    }


def connect():
    return psycopg.connect(**database_options())


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS messages ("
            "id SERIAL PRIMARY KEY, author TEXT, text TEXT)"
        )
        conn.execute(
            "ALTER TABLE messages ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ"
        )
        conn.execute(
            "ALTER TABLE messages ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP"
        )
    yield


app = FastAPI(lifespan=lifespan)
app.middleware("http")(observe_request)


class Message(BaseModel):
    author: str
    text: str


@app.get("/")
def index():
    return {"message": GREETING}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/messages")
def list_messages():
    with connect() as conn:
        rows = conn.execute(
            "SELECT author, text FROM messages ORDER BY id DESC"
        ).fetchall()
    return [{"author": author, "text": text} for author, text in rows]


@app.post("/messages")
def add_message(message: Message):
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (author, text) VALUES (%s, %s)",
            (message.author, message.text),
        )
    return {"ok": True}


@app.get("/version")
def version():
    return {"version": settings.app_version}


@app.get("/ready")
async def ready():
    try:
        async with asyncio.timeout(settings.db_connect_timeout + 1):
            async with await psycopg.AsyncConnection.connect(**database_options()) as conn:
                await conn.execute("SELECT 1")
    except (TimeoutError, psycopg.Error):
        raise HTTPException(status_code=503, detail="database unavailable") from None
    return {"status": "ready"}


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(content=generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


class AlertLabels(BaseModel):
    alertname: Literal["GuestbookHighRequestRate"]


class IncomingAlert(BaseModel):
    status: Literal["firing", "resolved"]
    labels: AlertLabels


class AlertNotification(BaseModel):
    status: Literal["firing", "resolved"]
    alerts: list[IncomingAlert]


@app.post("/alerts/webhook", status_code=204)
def alert_webhook(payload: AlertNotification, authorization: str = Header(default="")):
    token = settings.alert_webhook_token.get_secret_value()
    expected = f"Bearer {token}".encode()
    if not token or not secrets.compare_digest(authorization.encode(), expected):
        raise HTTPException(status_code=401, detail="invalid webhook credentials")
    logger.info("alert_received", payload=payload.model_dump(mode="json"))

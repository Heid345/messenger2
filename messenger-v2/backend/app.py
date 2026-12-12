import hmac
import logging
import os
import socket
import time

import psycopg2
from flask import Flask, jsonify, request

app = Flask(__name__)
HOSTNAME = socket.gethostname()  # имя контейнера, чтобы видеть балансировку
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("messenger")


def read_secret(name):
    """Секреты читаем из файлов (Docker secrets), а не из переменных окружения."""
    with open(os.environ[name + "_FILE"], encoding="utf-8") as f:
        return f.read().strip()


DB_PASSWORD = read_secret("DB_PASSWORD")
API_KEY = read_secret("API_KEY")


def db():
    for _ in range(10):
        try:
            return psycopg2.connect(
                host=os.environ["DB_HOST"], dbname=os.environ["DB_NAME"],
                user=os.environ["DB_USER"], password=DB_PASSWORD)
        except psycopg2.OperationalError:
            time.sleep(2)
    raise RuntimeError("DB unavailable")


def init():
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT pg_advisory_lock(42)")  # несколько бэкендов стартуют одновременно
    cur.execute("""CREATE TABLE IF NOT EXISTS messages(
        id SERIAL PRIMARY KEY, author TEXT NOT NULL,
        text TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now())""")
    conn.commit()
    conn.close()


def client_ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr)


@app.get("/health")
def health():
    return jsonify(status="ok", served_by=HOSTNAME)


@app.get("/messages")
def list_messages():
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT id, author, text, created_at FROM messages ORDER BY id DESC LIMIT 50")
    rows = [dict(id=r[0], author=r[1], text=r[2], created_at=r[3].isoformat()) for r in cur.fetchall()]
    conn.close()
    return jsonify(served_by=HOSTNAME, messages=rows)


@app.post("/messages")
def send_message():
    key = request.headers.get("X-API-Key", "")
    if not hmac.compare_digest(key, API_KEY):
        log.warning("SECURITY: invalid API key from %s", client_ip())
        return jsonify(error="unauthorized"), 401
    data = request.get_json(force=True)
    conn = db()
    cur = conn.cursor()
    cur.execute("INSERT INTO messages(author, text) VALUES (%s, %s) RETURNING id",
                (data["author"], data["text"]))
    mid = cur.fetchone()[0]
    conn.commit()
    conn.close()
    log.info("message %s stored by %s", mid, HOSTNAME)
    return jsonify(id=mid, served_by=HOSTNAME), 201


init()

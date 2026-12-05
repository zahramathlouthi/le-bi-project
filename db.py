"""Database connection helper. Owner: Member 1."""
import json
from pathlib import Path

import psycopg2

CONFIG_PATH = Path(__file__).parent / "config.json"


def load_config() -> dict:
    """Read config.json, or fall back to config.example.json."""
    path = CONFIG_PATH if CONFIG_PATH.exists() else CONFIG_PATH.with_name("config.example.json")
    return json.loads(path.read_text(encoding="utf-8"))


def get_connection(cfg: dict):
    """Return an open psycopg2 connection. Raises ConnectionError with a clear message."""
    try:
        return psycopg2.connect(
            host=cfg["host"], port=cfg["port"], dbname=cfg["database"],
            user=cfg["user"], password=cfg["password"], connect_timeout=5,
        )
    except psycopg2.OperationalError as e:
        raise ConnectionError(f"Could not connect to PostgreSQL: {e}") from e

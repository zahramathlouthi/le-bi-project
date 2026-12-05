"""Database connection helper. Owner: Member 1.

Public functions (used by every module and page):
    load_config()                      -> dict  (config.json, else config.example.json)
    save_config(cfg)                   -> writes config.json (git-ignored)
    get_connection(cfg)                -> open psycopg2 connection (raises ConnectionError)
    test_connection(cfg)               -> (ok: bool, message: str), never raises
    read_sql(cfg, query, params=None)  -> pandas.DataFrame
    execute(cfg, query, params=None)   -> number of rows affected
    run_sql_file(cfg, path)            -> runs a whole .sql script (e.g. sql/schema.sql)

Every error is turned into a ConnectionError whose message can be shown
directly to the decision-maker: st.error(str(e)).
cfg = {"host", "port", "database", "user", "password"}
"""
import json
from pathlib import Path

import pandas as pd
import psycopg2

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"
CONNECT_TIMEOUT = 5

# Tables that must exist once sql/schema.sql has been run
DW_TABLES = ["dim_date", "dim_heure", "dim_fournisseur", "dim_adresse",
             "dim_pays", "fact_commande", "etl_historique"]


# ---------------------------------------------------------------------
# Configuration file
# ---------------------------------------------------------------------
def load_config() -> dict:
    """Read config.json, or fall back to config.example.json."""
    path = CONFIG_PATH if CONFIG_PATH.exists() else CONFIG_PATH.with_name("config.example.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"host": "localhost", "port": 5432, "database": "dw_commandes",
                "user": "postgres", "password": ""}


def save_config(cfg: dict) -> None:
    """Save the connection settings to config.json (never pushed to GitHub)."""
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------
# Turning technical errors into clear messages
# ---------------------------------------------------------------------
def _clear_message(error, cfg) -> str:
    text = str(error).lower()
    if "password authentication failed" in text or "authentification par mot de passe" in text:
        return f"Mot de passe ou utilisateur incorrect pour « {cfg.get('user')} »."
    if "no password supplied" in text or "fe_sendauth" in text:
        return "Mot de passe manquant : veuillez le saisir."
    if ("does not exist" in text and "database" in text) or "n'existe pas" in text:
        return (f"La base « {cfg.get('database')} » n'existe pas. "
                "Créez-la dans pgAdmin puis exécutez sql/schema.sql.")
    if "could not translate host name" in text:
        return f"Hôte « {cfg.get('host')} » inconnu. Vérifiez son orthographe."
    if "timeout" in text or "timed out" in text:
        return f"Délai de connexion dépassé ({CONNECT_TIMEOUT} s). Vérifiez l'hôte et le réseau."
    if "connection refused" in text or "could not connect" in text or "connexion refusée" in text:
        return (f"Serveur PostgreSQL injoignable sur {cfg.get('host')}:{cfg.get('port')}. "
                "Vérifiez qu'il est démarré, ainsi que l'hôte et le port.")
    return f"Erreur PostgreSQL : {str(error).strip()}"


def _check_cfg(cfg: dict) -> None:
    missing = [k for k in ("host", "port", "database", "user") if not str(cfg.get(k, "")).strip()]
    if missing:
        raise ConnectionError("Paramètres de connexion incomplets : " + ", ".join(missing) + ".")
    try:
        port = int(cfg["port"])
    except (TypeError, ValueError):
        raise ConnectionError("Le port doit être un nombre (par défaut : 5432).")
    if not 1 <= port <= 65535:
        raise ConnectionError("Le port doit être compris entre 1 et 65535.")


# ---------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------
def get_connection(cfg: dict):
    """Return an open psycopg2 connection. Raises ConnectionError with a clear message.
    The caller must close it (conn.close())."""
    _check_cfg(cfg)
    try:
        return psycopg2.connect(
            host=cfg["host"], port=int(cfg["port"]), dbname=cfg["database"],
            user=cfg["user"], password=cfg.get("password", ""), connect_timeout=CONNECT_TIMEOUT,
        )
    except psycopg2.Error as e:
        raise ConnectionError(_clear_message(e, cfg)) from e
    except Exception as e:  # anything unexpected
        raise ConnectionError(f"Connexion impossible : {e}") from e


def test_connection(cfg: dict):
    """Test the connection AND check that the data warehouse tables exist.
    Returns (True, message) or (False, message). Never raises."""
    try:
        conn = get_connection(cfg)
    except ConnectionError as e:
        return False, str(e)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT version()")
            version = " ".join(cur.fetchone()[0].replace(",", " ").split()[:2])  # e.g. "PostgreSQL 16.4"
            cur.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = ANY(%s)",
                (DW_TABLES,),
            )
            present = {r[0] for r in cur.fetchall()}
        missing = [t for t in DW_TABLES if t not in present]
        if missing:
            return False, (f"Connexion réussie ({version}), mais tables absentes : "
                           f"{', '.join(missing)}. Exécutez sql/schema.sql.")
        return True, (f"Connexion réussie à « {cfg['database']} » ({version}). "
                      f"Les {len(DW_TABLES)} tables de l'entrepôt sont présentes.")
    except psycopg2.Error as e:
        return False, _clear_message(e, cfg)
    finally:
        conn.close()


# ---------------------------------------------------------------------
# Reading / writing
# ---------------------------------------------------------------------
def read_sql(cfg: dict, query: str, params=None) -> pd.DataFrame:
    """Run a SELECT and return a DataFrame. Raises ConnectionError on failure."""
    conn = get_connection(cfg)
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            columns = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchall() if cur.description else []
        return pd.DataFrame(rows, columns=columns)
    except psycopg2.Error as e:
        raise ConnectionError(f"Requête impossible : {str(e).strip()}") from e
    finally:
        conn.close()


def execute(cfg: dict, query: str, params=None) -> int:
    """Run INSERT/UPDATE/DELETE in one transaction. Returns the number of rows affected."""
    conn = get_connection(cfg)
    try:
        with conn:  # commit if OK, rollback otherwise
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.rowcount
    except psycopg2.Error as e:
        raise ConnectionError(f"Écriture impossible : {str(e).strip()}") from e
    finally:
        conn.close()


def run_sql_file(cfg: dict, path=SCHEMA_PATH) -> None:
    """Run a complete SQL script (e.g. to (re)create the data warehouse)."""
    try:
        script = Path(path).read_text(encoding="utf-8")
    except OSError:
        raise ConnectionError(f"Fichier SQL introuvable : {path}")
    conn = get_connection(cfg)
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(script)
    except psycopg2.Error as e:
        raise ConnectionError(f"Erreur dans le script SQL : {str(e).strip()}") from e
    finally:
        conn.close()

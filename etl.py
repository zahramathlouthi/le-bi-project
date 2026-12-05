"""ETL with pygrametl: load dimensions, then the fact table. Owner: Member 1.

Agreed interface:
    run(cfg, progress_cb=None, log_cb=None, source_files=None) -> stats
        progress_cb(fraction: float)   called with 0.0 -> 1.0
        log_cb(message: str)           called for each log line
        stats = {"status": "SUCCES" | "ECHEC",
                 "rows_read": int, "rows_rejected": int,
                 "rows_loaded": {table: n}, "errors": [str], "duration_s": float}

Helpers for the interface:
    preview_file(path) -> (first 10 rows, number of rows, number of columns)
    list_source_files() -> list of files found in data/
    get_history(cfg) -> DataFrame of past runs (table etl_historique)

Sources:
    data/Projet3.csv   (required)  orders, separator ";"
    data/pays.csv      (optional)  country reference: code_pays;nom_pays
                                   -> second source = multi-source bonus
The ETL is re-runnable: it empties the warehouse tables before loading.
"""
import re
import time
from pathlib import Path

import pandas as pd
import pygrametl
from pygrametl.tables import CachedDimension, FactTable

import db

DATA_DIR = Path(__file__).parent / "data"
MAIN_FILE = DATA_DIR / "Projet3.csv"
COUNTRY_FILE = DATA_DIR / "pays.csv"
SOURCE_EXTENSIONS = (".csv", ".txt", ".xlsx", ".xls")

EXPECTED_COLUMNS = ["id", "NomFournisseur", "AddressFournisseur", "idPays", "idPaysLivraison",
                    "DateLivraison", "TempsLivraison", "Qte", "PrixCommande"]
BAD_ADDRESSES = {"", "unknown", "talend@apres91"}
VALID_COUNTRY_CODES = range(1, 51)      # codes 1..50 are real; 0, 98, 99 -> 0 "Inconnu"
UNKNOWN_COUNTRY = 0
MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
        "Août", "Septembre", "Octobre", "Novembre", "Décembre"]


# =====================================================================
# Helpers used by the Sources page
# =====================================================================
def list_source_files(folder=DATA_DIR):
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in SOURCE_EXTENSIONS)


def _read_any(path):
    """Read a CSV (separator auto-detected) or an Excel file, everything as text."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")
    if path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path, dtype=str).fillna("")
    for encoding in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(path, sep=None, engine="python", dtype=str,
                               keep_default_na=False, encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Encodage du fichier non reconnu : {path.name}")


def preview_file(path):
    """Return (first 10 rows, number of rows, number of columns)."""
    df = _read_any(path)
    return df.head(10), len(df), df.shape[1]


def get_history(cfg):
    return db.read_sql(cfg, "SELECT * FROM etl_historique ORDER BY execution_id DESC")


# =====================================================================
# EXTRACT + TRANSFORM (cleaning with pandas)
# =====================================================================
def _duration_to_minutes(value):
    """'26:40.0' -> 26.67 ; '2006-02-29 06:41:36.000' -> 41.6 (keeps the mm:ss part)."""
    m = re.search(r"(\d{1,2}):(\d{2})(?:\.\d+)?\s*$", str(value))
    if not m:
        return None
    minutes, seconds = int(m.group(1)), int(m.group(2))
    if minutes >= 60 or seconds >= 60:
        return None
    return round(minutes + seconds / 60, 2)


def _country_code(value):
    try:
        code = int(float(value))
    except (TypeError, ValueError):
        return UNKNOWN_COUNTRY
    return code if code in VALID_COUNTRY_CODES else UNKNOWN_COUNTRY


def extract_transform(path, log):
    """Read Projet3.csv and return (clean DataFrame, rows_read, list of rejection reasons)."""
    raw = _read_any(path)
    missing = [c for c in EXPECTED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans {Path(path).name} : {', '.join(missing)}")
    rows_read = len(raw)
    log(f"Lecture de {Path(path).name} : {rows_read} lignes, {raw.shape[1]} colonnes")

    df = raw[EXPECTED_COLUMNS].apply(lambda s: s.str.strip())
    rejects = []

    # 1. Fully empty rows
    empty = (df == "").all(axis=1)
    for i in df.index[empty]:
        rejects.append(f"Ligne {i + 2} : ligne vide")
    df = df[~empty]

    # 2. Duplicates on the order id (keep the first occurrence)
    dup = df.duplicated(subset="id", keep="first")
    for i in df.index[dup]:
        rejects.append(f"Ligne {i + 2} : doublon de la commande id={df.at[i, 'id']}")
    df = df[~dup]

    # 3. Types: id, date, quantity, price, duration
    df["id_commande"] = pd.to_numeric(df["id"], errors="coerce")
    df["date_heure"] = pd.to_datetime(df["DateLivraison"], format="%d/%m/%Y %H:%M", errors="coerce")
    df["qte"] = pd.to_numeric(df["Qte"].str.replace(",", "."), errors="coerce")
    df["prix_commande"] = pd.to_numeric(df["PrixCommande"].str.replace(",", "."), errors="coerce")
    df["temps_livraison_min"] = df["TempsLivraison"].map(_duration_to_minutes)

    checks = [
        (df["id_commande"].isna(), "identifiant de commande invalide"),
        (df["NomFournisseur"] == "", "nom du fournisseur manquant"),
        (df["date_heure"].isna(), "date de livraison invalide"),
        (df["qte"].isna() | (df["qte"] <= 0), "quantité invalide"),
        (df["prix_commande"].isna() | (df["prix_commande"] < 0), "prix invalide"),
        (df["temps_livraison_min"].isna(), "temps de livraison invalide"),
    ]
    bad = pd.Series(False, index=df.index)
    for mask, reason in checks:
        for i in df.index[mask & ~bad]:
            rejects.append(f"Ligne {i + 2} (id={df.at[i, 'id']}) : {reason}")
        bad |= mask
    df = df[~bad].copy()

    # 4. Corrections (kept, not rejected)
    n_addr = df["AddressFournisseur"].str.lower().isin(BAD_ADDRESSES).sum()
    df["adresse"] = df["AddressFournisseur"].where(
        ~df["AddressFournisseur"].str.lower().isin(BAD_ADDRESSES), "Inconnue")
    df["code_origine"] = df["idPays"].map(_country_code)
    df["code_livraison"] = df["idPaysLivraison"].map(_country_code)
    n_country = int((df["code_origine"] == 0).sum() + (df["code_livraison"] == 0).sum())
    n_temps = int((~df["TempsLivraison"].str.match(r"^\d{2}:\d{2}(\.\d+)?$")).sum())
    df["prix_unitaire"] = (df["prix_commande"] / df["qte"]).round(6)
    df["id_commande"] = df["id_commande"].astype(int)

    log(f"Nettoyage : {len(rejects)} ligne(s) rejetée(s), {n_addr} adresse(s) → 'Inconnue', "
        f"{n_country} code(s) pays → 0 'Inconnu', {n_temps} durée(s) au format date corrigée(s)")
    return df, rows_read, rejects


def load_country_reference(log):
    """Second source (optional): data/pays.csv with code_pays;nom_pays -> dim_pays.libelle_pays."""
    if not COUNTRY_FILE.exists():
        log("Référentiel pays (data/pays.csv) absent : libellés par défaut 'Pays <code>'")
        return {}
    ref = _read_any(COUNTRY_FILE)
    ref.columns = [c.strip().lower() for c in ref.columns]
    if not {"code_pays", "nom_pays"} <= set(ref.columns):
        log("data/pays.csv ignoré : colonnes code_pays et nom_pays attendues")
        return {}
    mapping = {}
    for _, r in ref.iterrows():
        try:
            mapping[int(r["code_pays"])] = r["nom_pays"].strip()
        except ValueError:
            continue
    log(f"Référentiel pays chargé : {len(mapping)} pays (source n°2)")
    return mapping


def _open_history(cfg, files):
    """Insert an 'EN_COURS' row in etl_historique and return its id (committed)."""
    conn = db.get_connection(cfg)
    try:
        with conn, conn.cursor() as cur:
            cur.execute("INSERT INTO etl_historique (statut, fichiers_sources) "
                        "VALUES ('EN_COURS', %s) RETURNING execution_id", (files,))
            return cur.fetchone()[0]
    finally:
        conn.close()


# =====================================================================
# LOAD (pygrametl): dimensions first, then facts
# =====================================================================
def run(cfg, progress_cb=None, log_cb=None, source_files=None):
    start = time.time()
    errors, loaded = [], {}
    rows_read = rejected = 0
    logs = []

    def log(msg):
        logs.append(msg)
        if log_cb:
            log_cb(msg)

    def progress(fraction):
        if progress_cb:
            progress_cb(min(max(float(fraction), 0.0), 1.0))

    # main file = first selected file that is not the country reference
    candidates = [Path(f) for f in (source_files or []) if Path(f).name.lower() != COUNTRY_FILE.name]
    main_file = candidates[0] if candidates else MAIN_FILE
    run_id = None
    conn = None
    try:
        # --- open the run in etl_historique ---------------------------------
        progress(0.02)
        run_id = _open_history(cfg, main_file.name)
        log(f"Exécution ETL n°{run_id} démarrée")

        # --- extract + transform --------------------------------------------
        df, rows_read, rejects = extract_transform(main_file, log)
        rejected = len(rejects)
        errors.extend(rejects)
        countries = load_country_reference(log)
        progress(0.20)

        # --- connect pygrametl ----------------------------------------------
        conn = db.get_connection(cfg)
        target = pygrametl.ConnectionWrapper(connection=conn)
        target.setasdefault()

        cur = conn.cursor()
        cur.execute("TRUNCATE fact_commande, dim_date, dim_fournisseur, dim_adresse, dim_pays CASCADE")
        log("Tables de l'entrepôt vidées (rechargement complet)")
        # dim_heure: 24 fixed rows (re-created here in case schema.sql did not fill it)
        cur.execute("INSERT INTO dim_heure (heure_key, tranche) "
                    "SELECT h, CASE WHEN h <= 5 THEN 'Nuit' WHEN h <= 11 THEN 'Matin' "
                    "WHEN h <= 17 THEN 'Après-midi' ELSE 'Soir' END "
                    "FROM generate_series(0, 23) AS h ON CONFLICT (heure_key) DO NOTHING")

        dim_date = CachedDimension(
            name="dim_date", key="date_key",
            attributes=["date_complete", "jour", "mois", "nom_mois", "trimestre", "annee", "decennie"],
            lookupatts=["date_complete"],
            idfinder=lambda row, namemapping: int(row["date_complete"].strftime("%Y%m%d")))
        dim_fournisseur = CachedDimension(
            name="dim_fournisseur", key="fournisseur_key",
            attributes=["nom_fournisseur"], lookupatts=["nom_fournisseur"])
        dim_adresse = CachedDimension(
            name="dim_adresse", key="adresse_key",
            attributes=["adresse"], lookupatts=["adresse"])
        dim_pays = CachedDimension(
            name="dim_pays", key="pays_key",
            attributes=["code_pays", "libelle_pays"], lookupatts=["code_pays"])
        fact = FactTable(
            name="fact_commande",
            keyrefs=["id_commande", "date_key", "heure_key", "fournisseur_key", "adresse_key",
                     "pays_origine_key", "pays_livraison_key"],
            measures=["qte", "prix_commande", "temps_livraison_min", "prix_unitaire"])

        # --- 1. dimensions ---------------------------------------------------
        def pays_row(code):
            if code == UNKNOWN_COUNTRY:
                return {"code_pays": 0, "libelle_pays": "Inconnu"}
            return {"code_pays": code, "libelle_pays": countries.get(code, f"Pays {code}")}

        pays_ids = {}
        for code in sorted(set(df["code_origine"]) | set(df["code_livraison"])):
            pays_ids[code] = dim_pays.ensure(pays_row(int(code)))
        loaded["dim_pays"] = len(pays_ids)
        log(f"dim_pays : {len(pays_ids)} pays chargés")
        progress(0.30)

        date_ids = {}
        for d in sorted(df["date_heure"].dt.date.unique()):
            date_ids[d] = dim_date.ensure({
                "date_complete": d, "jour": d.day, "mois": d.month, "nom_mois": MOIS[d.month - 1],
                "trimestre": (d.month - 1) // 3 + 1, "annee": d.year, "decennie": d.year // 10 * 10})
        loaded["dim_date"] = len(date_ids)
        log(f"dim_date : {len(date_ids)} dates chargées")
        progress(0.40)

        fourn_ids = {n: dim_fournisseur.ensure({"nom_fournisseur": n})
                     for n in sorted(df["NomFournisseur"].unique())}
        loaded["dim_fournisseur"] = len(fourn_ids)
        log(f"dim_fournisseur : {len(fourn_ids)} fournisseurs chargés")

        adr_ids = {a: dim_adresse.ensure({"adresse": a}) for a in sorted(df["adresse"].unique())}
        loaded["dim_adresse"] = len(adr_ids)
        log(f"dim_adresse : {len(adr_ids)} adresses chargées")
        loaded["dim_heure"] = 24
        log("dim_heure : 24 heures (pré-remplie par schema.sql)")
        progress(0.50)

        # --- 2. fact table ---------------------------------------------------
        total = len(df)
        for n, r in enumerate(df.itertuples(index=False), start=1):
            fact.insert({
                "id_commande": r.id_commande,
                "date_key": date_ids[r.date_heure.date()],
                "heure_key": r.date_heure.hour,
                "fournisseur_key": fourn_ids[r.NomFournisseur],
                "adresse_key": adr_ids[r.adresse],
                "pays_origine_key": pays_ids[r.code_origine],
                "pays_livraison_key": pays_ids[r.code_livraison],
                "qte": float(r.qte),
                "prix_commande": float(r.prix_commande),
                "temps_livraison_min": float(r.temps_livraison_min),
                "prix_unitaire": float(r.prix_unitaire),
            })
            if n % 250 == 0 or n == total:
                progress(0.50 + 0.45 * n / total)
        loaded["fact_commande"] = total
        log(f"fact_commande : {total} commandes chargées")

        target.commit()
        status = "SUCCES"
        log("Chargement validé (commit)")

    except Exception as e:  # any failure: rollback, clear message, no crash
        status = "ECHEC"
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        message = str(e) if isinstance(e, (ConnectionError, FileNotFoundError, ValueError)) \
            else f"{type(e).__name__} : {e}"
        errors.insert(0, f"ETL interrompu : {message}")
        log(f"❌ ETL interrompu : {message}")
        loaded = {}
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    duration = round(time.time() - start, 2)
    # --- close the run in etl_historique (best effort) ---------------------
    if run_id is not None:
        try:
            db.execute(cfg,
                       "UPDATE etl_historique SET date_fin = CURRENT_TIMESTAMP, duree_secondes = %s, "
                       "statut = %s, lignes_lues = %s, lignes_chargees = %s, lignes_rejetees = %s, "
                       "message = %s WHERE execution_id = %s",
                       (duration, status, rows_read, loaded.get("fact_commande", 0), rejected,
                        errors[0] if status == "ECHEC" else "OK", run_id))
        except ConnectionError:
            pass
    log(f"Durée totale : {duration} s")
    progress(1.0)
    return {"status": status, "rows_read": rows_read, "rows_rejected": rejected,
            "rows_loaded": loaded, "errors": errors, "duration_s": duration, "log": logs}

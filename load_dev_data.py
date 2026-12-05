"""Quick loader: put the real Projet3.csv into the warehouse with pygrametl, so the
dashboard, OLAP and ML can be built on real data. Owner: Member 2.
Development tool only: the official ETL with full cleaning is etl.py (Member 1)."""
import csv
from datetime import datetime
from pathlib import Path

import pygrametl
from pygrametl.tables import CachedDimension, Dimension, FactTable

import db

CSV_PATH = Path(__file__).parent / "data" / "Projet3.csv"
MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
        "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
BAD_ADDRESSES = {"", "unknown", "talend@apres91"}


def tranche(hour):
    """Time slot of an hour, for dim_heure."""
    if hour < 6:
        return "Nuit"
    if hour < 12:
        return "Matin"
    if hour < 18:
        return "Après-midi"
    return "Soir"


def to_minutes(text):
    """'26:40.0' -> 26.67 minutes. Anything else (bad value) -> None."""
    try:
        minutes, seconds = text.split(":")
        return round(int(minutes) + float(seconds) / 60, 2)
    except ValueError:
        return None


def pays_row(code):
    return {"code_pays": code, "libelle_pays": "Inconnu" if code == 0 else f"Pays {code}"}


def main():
    conn = db.get_connection(db.load_config())
    cw = pygrametl.ConnectionWrapper(connection=conn)

    # 1. Empty the tables so the script can be re-run (facts first: they point to the dimensions).
    #    Do this BEFORE describing the tables: pygrametl reads the highest key at that moment.
    for table in ["fact_commande", "dim_date", "dim_heure", "dim_fournisseur", "dim_adresse", "dim_pays"]:
        cw.execute(f"DELETE FROM {table}")

    # 2. Describe each table to pygrametl
    dim_date = CachedDimension(
        name="dim_date", key="date_key",
        attributes=["date_complete", "jour", "mois", "nom_mois", "trimestre", "annee", "decennie"],
        lookupatts=["date_complete"])
    dim_heure = Dimension(name="dim_heure", key="heure_key", attributes=["tranche"])
    dim_fournisseur = CachedDimension(
        name="dim_fournisseur", key="fournisseur_key", attributes=["nom_fournisseur"])
    dim_adresse = CachedDimension(
        name="dim_adresse", key="adresse_key", attributes=["adresse"])
    dim_pays = CachedDimension(
        name="dim_pays", key="pays_key", attributes=["code_pays", "libelle_pays"],
        lookupatts=["code_pays"])
    fact = FactTable(
        name="fact_commande",
        keyrefs=["id_commande", "date_key", "heure_key", "fournisseur_key", "adresse_key",
                 "pays_origine_key", "pays_livraison_key"],
        measures=["qte", "prix_commande", "temps_livraison_min", "prix_unitaire"])

    # 3. dim_heure is fixed: the 24 hours of the day
    for hour in range(24):
        dim_heure.insert({"heure_key": hour, "tranche": tranche(hour)})

    # 4. Read the CSV row by row; ensure() = "find this member, or insert it and return its key"
    loaded, skipped, seen_ids = 0, 0, set()
    with open(CSV_PATH, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            # Minimal cleaning: skip empty rows, duplicates and unreadable dates
            order_id = row["id"].strip()
            if not order_id or order_id in seen_ids:
                skipped += 1
                continue
            try:
                when = datetime.strptime(row["DateLivraison"], "%d/%m/%Y %H:%M")
            except ValueError:
                skipped += 1
                continue
            seen_ids.add(order_id)

            date_row = {
                "date_key": int(when.strftime("%Y%m%d")),
                "date_complete": when.date(),
                "jour": when.day,
                "mois": when.month,
                "nom_mois": MOIS[when.month - 1],
                "trimestre": (when.month - 1) // 3 + 1,
                "annee": when.year,
                "decennie": when.year // 10 * 10,
            }
            adresse = row["AddressFournisseur"].strip()
            if adresse.lower() in BAD_ADDRESSES:
                adresse = "Inconnue"
            qte = float(row["Qte"])
            prix = float(row["PrixCommande"])

            fact.insert({
                "id_commande": int(order_id),
                "date_key": dim_date.ensure(date_row),
                "heure_key": when.hour,
                "fournisseur_key": dim_fournisseur.ensure({"nom_fournisseur": row["NomFournisseur"].strip()}),
                "adresse_key": dim_adresse.ensure({"adresse": adresse}),
                "pays_origine_key": dim_pays.ensure(pays_row(int(row["idPays"]))),
                "pays_livraison_key": dim_pays.ensure(pays_row(int(row["idPaysLivraison"]))),
                "qte": qte,
                "prix_commande": prix,
                "temps_livraison_min": to_minutes(row["TempsLivraison"]),
                "prix_unitaire": round(prix / qte, 4) if qte else None,
            })
            loaded += 1

    cw.commit()
    cw.close()
    print(f"Done: {loaded} orders loaded, {skipped} rows skipped.")


if __name__ == "__main__":
    main()
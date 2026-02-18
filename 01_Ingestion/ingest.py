import requests
import sqlite3
import json
import time
import os
import argparse
from pathlib import Path

# ==============================
# CONFIG (use environment variables or CLI args for secrets)
# ==============================

BASE_URL = os.environ.get("DIP_BASE_URL", "https://search.dip.bundestag.de/api/v1/drucksache-text")
API_KEY = os.environ.get("DIP_API_KEY")  # set via env var for public repos

DEFAULT_DB = "kleine_anfragen_wp21.db"

PAGE_SIZE = int(os.environ.get("INGEST_PAGE_SIZE", 10))  # max laut API
SLEEP = float(os.environ.get("INGEST_SLEEP", 1))        # schonend für API


# ==============================
# DATABASE
# ==============================

def init_db():
    db_file = os.environ.get("INGEST_DB_FILE") or DEFAULT_DB
    Path(db_file).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_file)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS ing_drucksachen (
        pk_id INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT ,

        drucksachetyp TEXT,
        typ TEXT,
        dokumentnummer TEXT,
        wahlperiode INTEGER,
        herausgeber TEXT,

        vorgang_id TEXT,
        vorgang_titel TEXT,
        vorgang_typ TEXT,

        urheber TEXT,

        pdf_url TEXT,
        datum TEXT,

        autoren TEXT,

        text TEXT
    )
    """)

    conn.commit()
    return conn


# ==============================
# API
# ==============================

def fetch_page(cursor=None):
    if cursor is None:

        params = {
            "f.vorgangstyp": "Kleine Anfrage",
            "f.drucksachetyp": "Kleine Anfrage",
            "f.wahlperiode": 21,
            # "f.datum.start": "2025-06-01",
            # "f.datum.end": "2025-06-30",
            "rows": PAGE_SIZE# ,
            #"cursor": offset
        }
    else:
        params = {
            "f.vorgangstyp": "Kleine Anfrage",
            "f.drucksachetyp": "Kleine Anfrage",
            "f.wahlperiode": 21,
            # "f.datum.start": "2025-06-01",
            # "f.datum.end": "2025-06-30",
            "rows": PAGE_SIZE,
            "cursor": cursor
        }

    headers = {
        "authorization": f"ApiKey {API_KEY}" if API_KEY else None
    }

    r = requests.get(
        BASE_URL,
        params=params,
        headers=headers,
        timeout=30
    )

    r.raise_for_status()

    return r.json()


# ==============================
# DATA EXTRACTION
# ==============================

def parse_doc(doc):

    # Vorgang
    vorgang_id = None
    vorgang_titel = None
    vorgang_typ = None

    if doc.get("vorgangsbezug"):
        v = doc["vorgangsbezug"][0]
        vorgang_id = v.get("id")
        vorgang_titel = v.get("titel")
        vorgang_typ = v.get("vorgangstyp")

    # Urheber
    urheber = []
    for u in doc.get("urheber", []):
        if "titel" in u:
            urheber.append(u["titel"])

    # Autoren
    autoren = []
    for a in doc.get("autoren_anzeige", []):
        autoren.append(a.get("titel"))

    # PDF
    pdf_url = None
    datum = None

    fundstelle = doc.get("fundstelle")

    if fundstelle:
        pdf_url = fundstelle.get("pdf_url")
        datum = fundstelle.get("datum")

    return {

        "id": doc.get("id"),

        "drucksachetyp": doc.get("drucksachetyp"),
        "typ": doc.get("typ"),
        "dokumentnummer": doc.get("dokumentnummer"),
        "wahlperiode": doc.get("wahlperiode"),
        "herausgeber": doc.get("herausgeber"),

        "vorgang_id": vorgang_id,
        "vorgang_titel": vorgang_titel,
        "vorgang_typ": vorgang_typ,

        "urheber": json.dumps(urheber, ensure_ascii=False),

        "pdf_url": pdf_url,
        "datum": datum,

        "autoren": json.dumps(autoren, ensure_ascii=False),

        "text": doc.get("text")
    }


# ==============================
# STORAGE
# ==============================

def store(conn, data):

    cur = conn.cursor()

    cur.execute("""
    INSERT OR REPLACE INTO ing_drucksachen (

        id,
        drucksachetyp,
        typ,
        dokumentnummer,
        wahlperiode,
        herausgeber,

        vorgang_id,
        vorgang_titel,
        vorgang_typ,

        urheber,

        pdf_url,
        datum,

        autoren,

        text
    )
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (

        data["id"],
        data["drucksachetyp"],
        data["typ"],
        data["dokumentnummer"],
        data["wahlperiode"],
        data["herausgeber"],

        data["vorgang_id"],
        data["vorgang_titel"],
        data["vorgang_typ"],

        data["urheber"],

        data["pdf_url"],
        data["datum"],

        data["autoren"],

        data["text"]
    ))

    conn.commit()


# ==============================
# MAIN
# ==============================

def main():

    print("Starte Import...")

    conn = init_db()

    offset = 0
    cursor = None
    total = None
    count = 0

    while True:

        print(f"Lade Offset {cursor}...")

        data = fetch_page(cursor)
        cursor = data.get("cursor")
        if total is None:
            total = data["numFound"]
            print(f"Gesamt: {total}")

        docs = data.get("documents", [])

        if not docs:
            break

        for doc in docs:

            parsed = parse_doc(doc)
            store(conn, parsed)

            count += 1

        # offset += PAGE_SIZE

        print(f"Gespeichert: {count}/{total}")

        time.sleep(SLEEP)

    conn.close()

    print("Fertig.")
    print(f"Importiert: {count} Datensätze")


# ==============================
# RUN
# ==============================

if __name__ == "__main__":
    main()

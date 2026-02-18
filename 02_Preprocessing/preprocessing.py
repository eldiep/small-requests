import sqlite3
import json
import re
import os
import openai
from pathlib import Path


# =========================
# KONFIG
# =========================

DB_PATH = os.environ.get("PP_DB_PATH") or os.path.abspath("kleine_anfragen_wp21.db")

USE_LLM = os.environ.get("PP_USE_LLM", "true").lower() in ("1", "true", "yes")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")  # set this in your environment

MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


# =========================
# OPENAI SETUP
# =========================

if USE_LLM:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not set in environment but PP_USE_LLM is true")
    openai.api_key = OPENAI_API_KEY


# =========================
# REGEX FALLBACK
# =========================

def extract_questions_regex(text):

    questions = []

    main_pattern = re.compile(r"\n\s*(\d+)\.\s+(.*)")
    sub_pattern = re.compile(r"\n\s*[a-z]\)\s+(.*)")

    lines = text.split("\n")

    current_main = None

    for line in lines:

        main = main_pattern.match(line)
        sub = sub_pattern.match(line)

        if main:

            current_main = main.group(1)

            questions.append({
                "nummer": main.group(1),
                "ebene": "hauptfrage",
                "inhalt": main.group(2).strip(),
                "bezug": None
            })

        elif sub and current_main:

            questions.append({
                "nummer": current_main,
                "ebene": "unterfrage",
                "inhalt": sub.group(1).strip(),
                "bezug": current_main
            })

    return questions


# =========================
# LLM EXTRAKTION
# =========================

def extract_questions_llm(text):

    prompt = f"""
Du bist ein Analysewerkzeug für parlamentarische Dokumente.

Extrahiere aus dem folgenden Text alle gestellten Fragen.

Gib AUSSCHLIESSLICH valides JSON zurück.

Format:

[
  {{
    "nummer": "1",
    "ebene": "hauptfrage|unterfrage",
    "inhalt": "...",
    "bezug": null|"1"
  }}
]

Regeln:
- nummer = Hauptnummer
- unterfrage = a), b), c) etc.
- Bezug = Nummer der Hauptfrage
- Keine Erklärungen
- Kein Markdown

Text:
{text}
"""

    try:

        response = openai.ChatCompletion.create(

            model=MODEL,

            messages=[
                {"role": "system", "content": "Du gibst nur JSON aus."},
                {"role": "user", "content": prompt}
            ],

            temperature=0
        )

        content = response["choices"][0]["message"]["content"].strip()

        return json.loads(content)

    except Exception as e:

        print("LLM Fehler, Fallback aktiv:", e)

        return extract_questions_regex(text)


# =========================
# SCHEMA
# =========================

def create_pp_schema(conn):

    cur = conn.cursor()

    cur.executescript("""

    PRAGMA foreign_keys = ON;


    CREATE TABLE IF NOT EXISTS pp_drucksachen (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        ing_id INTEGER UNIQUE,

        drucksachetyp TEXT,
        typ TEXT,
        dokumentnummer TEXT,
        wahlperiode INTEGER,

        herausgeber TEXT,

        vorgang_id INTEGER,
        vorgang_titel TEXT,
        vorgang_typ TEXT,

        url TEXT,
        datum TEXT,

        text TEXT
    );


    CREATE TABLE IF NOT EXISTS pp_autoren (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        name TEXT UNIQUE
    );


    CREATE TABLE IF NOT EXISTS pp_drucksache_autoren (

        drucksache_id INTEGER,
        autor_id INTEGER,

        PRIMARY KEY (drucksache_id, autor_id),

        FOREIGN KEY (drucksache_id)
            REFERENCES pp_drucksachen(id),

        FOREIGN KEY (autor_id)
            REFERENCES pp_autoren(id)
    );


    CREATE TABLE IF NOT EXISTS pp_fragen (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        drucksache_id INTEGER,

        nummer TEXT,
        ebene TEXT,
        inhalt TEXT,
        bezug TEXT,

        FOREIGN KEY (drucksache_id)
            REFERENCES pp_drucksachen(id)
    );

    """)

    conn.commit()


# =========================
# AUTOREN
# =========================

def get_or_create_author(cur, name):

    cur.execute("""
        SELECT id FROM pp_autoren
        WHERE name = ?
    """, (name,))

    row = cur.fetchone()

    if row:
        return row[0]

    cur.execute("""
        INSERT INTO pp_autoren (name)
        VALUES (?)
    """, (name,))

    return cur.lastrowid


# =========================
# PIPELINE
# =========================

def migrate():
    print("DB:", DB_PATH)

    db_dir = Path(DB_PATH).parent
    db_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    create_pp_schema(conn)

    cur = conn.cursor()


    # Ingest laden
    cur.execute("SELECT * FROM ing_drucksachen")

    rows = cur.fetchall()

    print(f"{len(rows)} Datensätze gefunden")


    for idx, row in enumerate(rows, 1):

        print(f"Verarbeite {idx}/{len(rows)}")


        # -----------------------
        # Drucksache
        # -----------------------

        cur.execute("""
        INSERT OR IGNORE INTO pp_drucksachen (

            ing_id,

            drucksachetyp,
            typ,
            dokumentnummer,
            wahlperiode,

            herausgeber,

            vorgang_id,
            vorgang_titel,
            vorgang_typ,

            url,
            datum,

            text
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (

            row["id"],

            row["drucksachetyp"],
            row["typ"],
            row["dokumentnummer"],
            row["wahlperiode"],

            row["herausgeber"],

            row["vorgang_id"],
            row["vorgang_titel"],
            row["vorgang_typ"],

            row["pdf_url"],
            row["datum"],

            row["text"]
        ))


        # ID holen
        cur.execute("""
            SELECT id FROM pp_drucksachen
            WHERE ing_id = ?
        """, (row["id"],))

        drucksache_id = cur.fetchone()["id"]


        # -----------------------
        # Autoren
        # -----------------------

        try:
            authors = json.loads(row["autoren"])
        except:
            authors = []

        for name in authors:

            name = name.strip()

            if not name:
                continue

            author_id = get_or_create_author(cur, name)

            cur.execute("""
                INSERT OR IGNORE INTO pp_drucksache_autoren
                (drucksache_id, autor_id)
                VALUES (?, ?)
            """, (drucksache_id, author_id))
        conn.commit()


        # -----------------------
        # Fragen (LLM / Fallback)
        # -----------------------

        text = row["text"]

        if not text:
            continue


        if USE_LLM:
            questions = extract_questions_llm(text)
        else:
            questions = extract_questions_regex(text)


        for q in questions:

            cur.execute("""
                INSERT INTO pp_fragen
                (drucksache_id, nummer, ebene, inhalt, bezug)
                VALUES (?, ?, ?, ?, ?)
            """, (
                drucksache_id,
                q.get("nummer"),
                q.get("ebene"),
                q.get("inhalt"),
                q.get("bezug")
            ))
            conn.commit()


    conn.commit()
    conn.close()

    print("Preprocessing abgeschlossen.")


# =========================
# START
# =========================

if __name__ == "__main__":
    migrate()

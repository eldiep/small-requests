# Kleine Anfragen - Analyse (Repo aufräumen)

Dieses Repository enthält ein kleines Python-Projekt zur Ingestion und Preprocessing von "Kleinen Anfragen" des Deutschen Bundestages mit optionaler LLM-gestützter Frage-Extraktion.

Wichtig: Dieses Repository wurde bereinigt, so dass keine API-Keys oder sensible Daten mehr hartkodiert im Quellcode vorhanden sind. Bitte entferne alte sensible Dateien aus der Git-Historie, siehe Abschnitt "Sicherheit".

## Inhalt / Struktur

- `01_Ingestion/ingest.py` - Skript, das die DIP-API abfragt und Rohdaten in eine SQLite-Datenbank schreibt.
- `02_Preprocessing/preprocessing.py` - Skript zur Normalisierung der Daten, Aufspaltung von Fragen, Autoren etc. Optional LLM-gestützt.
- `assets/` - Hilfsdateien / zusätzliche Ressourcen (falls vorhanden)
- `Pipeline.md` - Kurze Beschreibung der Verarbeitungsschritte
- `Umsetzungskonzept.md` - Ausführliches Konzept und Sicherheits-/Ethik-Hinweise
- `requirements.txt` - Python-Abhängigkeiten

## Erste Schritte (lokal)

1. Repo klonen
2. Virtuelle Umgebung erstellen und aktivieren

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3. Umgebungsvariablen setzen (PowerShell Beispiel):

```powershell
$env:DIP_API_KEY = "<dein-dip-api-key>"
$env:OPENAI_API_KEY = "<dein-openai-key>"
$env:INGEST_DB_FILE = "kleine_anfragen_wp21.db"  # optional
$env:PP_DB_PATH = "kleine_anfragen_wp21.db"     # optional
```

Alternativ kannst du eine `.env`-Datei verwenden und `python-dotenv` einbinden (nicht automatisch geladen).

## Verwendung

- Ingestion starten:

```powershell
python 01_Ingestion\ingest.py
```

- Preprocessing (migrate / transform):

```powershell
python 02_Preprocessing\preprocessing.py
```

Hinweis: Beide Skripte lesen API-Keys und Pfade aus Umgebungsvariablen. Das verhindert hartkodierte Secrets im Code.

## Sicherheit / Public Release

- Entferne unbedingt sensible Dateien und Secrets aus der Git-Historie, falls diese bereits committet wurden. Beispiel: `git filter-repo` oder `git filter-branch`. Eine einfache Anleitung:

  - Lokales Backup erstellen
  - `git filter-repo --path path/to/secret --invert-paths` o.ä. verwenden
  - Force-push in ein neues Repo

- `.gitignore` enthält bereits Einträge für Datenbanken und `.env`.

- Dokumentiere in den Releases oder im README, welche Daten (öffentliche Bundestagsdokumente) verwendet werden und welche Auswertungen erfolgen. Behalte Ethik- und Legal-Hinweise aus `Umsetzungskonzept.md`.

## Beiträge

Siehe `CONTRIBUTING.md` für Hinweise zum Mitmachen.

## Lizenz

MIT (siehe `LICENSE`)

## ToDo / Nächste Schritte

- Tests hinzufügen (unit tests für Parser und Regex-Fallback)
- CI (GitHub Actions) hinzufügen
- Optional: kleine CLI mit Click / Typer
- Prompt- und Modell-Versionsverwaltung dokumentieren

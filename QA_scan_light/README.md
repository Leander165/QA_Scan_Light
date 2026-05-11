# QA Scan Light

Lokale Streamlit webapp voor het invullen van de QA Scan Light, inclusief:

- scansessies per klant, team, datum en scanversie
- meerdere inzendingen per sessie
- spider chart en scorekaartjes per categorie
- automatische mini-rapportage met top 3 verbeterpunten
- zicht op teamverschillen per categorie
- PDF-export van de rapportage

## Installatie

```bash
cd qa_scan_light
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Op Mac/Linux:

```bash
cd qa_scan_light
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

De resultaten worden lokaal opgeslagen in `qa_scan_light.db`.

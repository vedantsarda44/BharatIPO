# BharatIPO

**Understand before you apply.** A source-first IPO research reader with English, Hindi and Hinglish explanations and semantic discovery powered only by BharatGen Param 2 Embedding.

## Status

Implementation in progress. Historical Swiggy is the first target. Do not describe any feature as tested until its actual test is logged. No public deployment or submission is authorized.

## Setup

Python 3.11+ is recommended. In PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Place a fresh, authorized event key in the ignored `.env`. Keep its value private. Configure only the verified endpoint and model name shown in `.env.example`. Without a key, the reader and explicitly labeled keyword search remain available. Do not put credentials in the browser.

```powershell
python -m uvicorn src.bharatipo.main:app --reload
```

Open `http://127.0.0.1:8000`. After setup, index only approved evidence with the documented command. The corpus is historical and does not indicate current IPO status.

## Model call inventory

Only the server-side provider adapter may call Param 2 Embedding. The authenticated portal documents one embeddings request for offline passage indexing and one query embedding for each semantic user submission. Browsing, summaries, glossary, facts, templates, keyword search and readiness checks make no model calls. Evaluation calls are enumerated in its run ledger. The exact input count, attempts, timings, response validation and actual output must be recorded after a real run. No call has yet been made from BharatIPO.

## Evidence and data

See [v1 contracts](docs/contracts.md), the [contributor rules](AGENTS.md) and `data/content.json` when reviewed content is available. Every figure must link to its official document, section, printed and PDF page, time, unit, entity and basis. Source PDFs, vectors and secrets stay outside Git unless publication rights are explicitly cleared.

## Evaluation and limitations

The `evaluation/` directory will contain actual queries, outputs, scores, failures and language coverage. Semantic performance, usability and API availability are currently unverified. The public event states that the original API period ends at 6 PM IST on 17 December and submission closes at 9 PM. No API extension is assumed.


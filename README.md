# BharatIPO

**Understand before you apply.** A source-first IPO research reader with English, Hindi and Hinglish query retrieval, transparent financial facts, dated prospectus evidence and Param 2 Embedding.

## Current release

The local application covers one historical issuer, Swiggy Limited, using its prospectus dated 8 November 2024. The release contains 27 reviewed search paraphrases, 72 source-linked facts, and 16 approved summary groups in each of English, Hindi, and Hinglish. It does not describe Swiggy as a current IPO.

The owner approved the Hindi and Hinglish summaries for release on 17 December 2026. They are active in this release and linked to the same prospectus evidence and fact records as the English summaries. Approval reflects the owner’s release decision. The localized wording has not had a separate native-speaker review. Hindi and Hinglish questions were also tested against the English evidence.

Semantic mode retrieves and cites approved prospectus evidence using Param 2. A small development set calibrates confidence thresholds. Supported answers appear only when the selected evidence group passes those thresholds and an approved answer exists in the chosen language. Keyword mode is available without a model call.

## Competitive review

A dated, source-linked comparison with Chittorgarh, IPOWatch, and InvestorGain is in [`docs/competitive-review.md`](docs/competitive-review.md). It includes a weighted score, methodology, release improvements, and limitations.

## Archived product screenshots

The saved screenshots below predate the 17 December 2026 chapter-rail redesign. They show the earlier layout and should not be used as current submission visuals. The updated local reader was visually checked at 320, 390, and 1440 pixels; the repository screenshot files have not yet been regenerated.

![Swiggy filing reader on desktop](docs/screenshots/reader-desktop.png)

![Swiggy filing reader on mobile](docs/screenshots/reader-mobile.png)

![Fresh issue and OFS comparison on desktop](docs/screenshots/offer-mix-desktop.png)

![Fresh issue and OFS comparison on mobile](docs/screenshots/offer-mix-mobile.png)

## Quick start

Use Python 3.13 or another supported Python 3.11+ release. In PowerShell, create an environment and install the pinned dependencies.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Put an active authorized event key in the ignored local `.env`. Never paste a key into chat, logs or source control. The provider endpoint and model are fixed to the values verified in `.env.example`.

Start the reader with:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.bharatipo.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The built index is local and ignored by Git. `python scripts/build_index.py` reuses a matching local index and makes no API calls. Reuse checks the model, provider, ordered passage IDs and passage-text hashes, so summary-only copy edits do not trigger a fresh embedding run. Use `--force` only when you intentionally need to rebuild it. Building an index makes one provider request per approved passage and stops without retries on the first failure.

## Verified provider setup

The authenticated event portal specifies `POST https://api-3cf4b59f.bharatgen.com/v1/embeddings`, Bearer authentication, model `param2-embedding`, and an `input` string or array. The client sends a descriptive `BharatIPO/1.0` User-Agent because Cloudflare blocked the default Python client signature with error 1010. The real application client returned a validated, normalized 2,048-dimensional embedding.

`evaluation/run-ledger.json` records the full accounting. Across indexing, development, held-out, post-cutoff smoke, UI and multilingual checks, the application made 107 HTTP request attempts. 105 returned HTTP 200 and two early diagnostics returned Cloudflare HTTP 403 before the User-Agent fix. The ledger contains no key or vectors. Runtime behavior has no retries, generation, reranker, translation model or hidden model call. Semantic search makes one query embedding request. Keyword search, page rendering, summaries, facts and readiness checks make none.

The authenticated Param endpoint was checked again at 6:50 PM IST on 17 December 2026, after the originally stated 6 PM cutoff. That single request returned a normalized 2,048-dimensional vector. The event's revised expiry is unknown. `BHARATIPO_CUTOFF` is therefore an optional local safety setting and is blank by default. Each semantic query makes one request without retries. If event access ends, the app reports the provider failure and the evidence reader and keyword mode remain available. The successful smoke check is point-in-time evidence and does not guarantee future availability.

## Evaluation

`evaluation/retrieval-development_pilot-results.json` records 15 development questions across English, Hindi and Hinglish. Semantic Recall@3 was 0.84 and keyword Recall@3 was 0.68. This set was used while tuning intent rules, so it is not held out.

`evaluation/retrieval-heldout-results.json` records a separate 9-question test. Semantic Recall@3 was 0.8222 versus 0.6889 for keyword search. Semantic Hit@1 was 0.5556 versus 0.7778 for keyword, and MRR@3 was 0.7593 versus 0.7778. The small sample does not show a universal advantage for semantic search. All returned citations in both runs resolved to approved evidence, official PDF URLs and one-based pages.

`evaluation/multilingual-exploration-v1-results.json` records 12 exploratory Marathi, Gujarati, Tamil and Bengali queries after deterministic topic hints were added. Semantic Recall@3 was 0.7333 versus 0.4167 for keyword search. This set informed the topic-hint changes, so it is development evidence rather than a held-out benchmark.

`evaluation/multilingual-exploration-v2-results.json` records a fresh 20-query check, five per language, across use of proceeds, debt, OFS, delivery-partner risk and business description. Semantic Recall@3 was 0.83, Hit@1 was 0.80 and MRR@3 was 0.85. Keyword search scored 0.15 on all three measures. All 20 responses had valid prospectus citations. This is a small exploratory test. The question wording and labels have not been reviewed by native speakers, and it does not demonstrate localized answer summaries.

Five unsupported, stale, advice and out-of-scope controls passed. Three returned a refusal or abstention without a model call. Two returned related evidence only, with no direct answer. Retrieval metrics do not measure answer quality or financial advice quality.

Run the offline suite with `.\.venv\Scripts\python.exe -m pytest -q`. The latest run passed 76 tests with one Starlette deprecation warning. Earlier Edge checks covered 320, 390, 800 and 1440 pixels, keyboard jumps, evidence opening, overflow, and browser errors. After the chapter-rail redesign, the updated layout was visually checked at 320, 390 and 1440 pixels. The section rail correctly tracks a Financials jump and its source button opens the evidence pane. New screenshots and a full keyboard audit still need to be completed before external release.

## Scope and limitations

- Swiggy is the only active issuer. Hyundai Motor India and Bajaj Housing Finance remain out of the release.
- English summaries and facts are reviewed. Hindi and Hinglish summaries are owner-approved for this release, with no separate native-speaker validation.
- The risk section contains selected prospectus disclosures, not an exhaustive risk ranking.
- There are no investment recommendations, listing forecasts, grey-market prices or live IPO-open claims.
- The source PDF is linked to SEBI and is not redistributed. Vectors and the SQLite cache are local, ignored artifacts.
- This public repository is provided for the BharatGen Embeddathon entry. No live public app deployment is included.

See [the project entry](docs/submission-description.md), [interface design notes](docs/design-notes.md), [source credits](docs/SOURCE-CREDITS.md), [v1 contracts](docs/contracts.md), [the active content manifest](data/manifest.json) and [the evaluation folder](evaluation/README.md).

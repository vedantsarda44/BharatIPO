# BharatIPO v1 contracts

Frozen on 17 December 2026 for the first integration. Change only through the integration lead. Local HTML and same-origin JSON routes call the same services. All examples are illustrative until tied to the reviewed corpus and an actual run.

## Corpus JSON (`data/content.json`)

Top-level fields are `schema_version`, `release_id`, `updated_at`, `ipos`, `documents`, `passages`, `facts`, `summaries`, `terms`.

- IPO: `id`, `name`, `issuer_status` (`historical` or `unknown`), `coverage` (honest topic labels), `document_ids`.
- Document: `id`, `ipo_id`, `type`, `date`, `title`, `listing_url`, `pdf_url`, `page_count`, `sha256`.
- Passage: `id`, `ipo_id`, `document_id`, `section`, `printed_page`, `pdf_page`, `language`, `topic`, `answer_group`, `subject`, `basis`, `period_end`, `text`, `review_status`. Each page citation is one-based. Passage `text` is minimal evidence permitted for publication, or a vetted search paraphrase visibly labelled as such.
- Fact: `id`, `ipo_id`, `metric`, `subject`, `value` (decimal string or null), `raw_unit`, `currency`, `basis`, `period_end`, `qualifier`, `note`, `source_passage_ids`, `review_status`. Preserve raw values; conversions use `Decimal`. Each issuer fact has one or more supporting passage IDs.
- Summary: `ipo_id`, `locale` (`en`, `hi`, `hinglish`), `topic`, `text`, `review_status`, `source_passage_ids`, `fact_ids`. `topic` is `overview` or a retrieval `answer_group` key. Group summaries cite the approved passages for that group.
- Term: `id`, `locale`, `label`, `definition`, `example`, `review_status`, `source_passage_ids`.

Only `review_status: approved` records render in the reader and API. Draft Hindi and Hinglish copy remains outside the active release until reviewed by a human language reviewer. Foreign IPO references in documents, facts, summaries and evidence are rejected at startup. The content hash covers canonical UTF-8 JSON. Embedding cache validity uses the release ID, ordered passage IDs and text hashes, provider identity and dimension, so a summary-only copy edit can reuse the existing passage vectors. The retrieval policy carries a passage hash and remains valid only while that evidence fingerprint matches.

## HTTP API

| Method/path | Input | Output |
|---|---|---|
| `GET /api/ipos` | none | `{release_id, items:[IPO]}` |
| `GET /api/ipos/{ipo_id}` | `locale=en|hi|hinglish` | `{release_id, ipo, documents, summaries, facts, terms}` |
| `POST /api/ipos/{ipo_id}/ask` | `{question, locale, mode:"semantic"|"keyword", history:[{question, topic, evidence_ids}]}`; max question 400 Unicode code points; keep last 4 user turns in browser memory | `{outcome, mode, answer, localized_copy, facts, citations, related_passages, clarification, terms, call_count}` |
| `GET /api/evidence/{passage_id}` | none | `{passage, document}` |
| `GET /api/terms/{term_id}?locale=` | locale | `{term}` |
| `GET /health/live` | none | `{alive:true}` |
| `GET /health/ready` | none | `{reader, semantic, reason, release_id}`; no implicit model probe |

`Ask` outcomes are `answer`, `localized_explanation`, `related_evidence`, `clarify`, `abstain`, or `refused`. Every material claim exposes applicable source pages. The response does not expose similarity as a probability. Semantic answer confidence compares the selected answer group with competing groups before answer-group narrowing. Without a release-matched approved policy, semantic mode returns evidence only. History IDs are resolved against approved evidence for the selected IPO. Context is derived from the latest validated passage, never from the client-provided topic string. Errors are `{error:{code,message,retryable}}`. A provider error is generic and contains no upstream body or credentials. `mode` is returned for every result so keyword mode cannot appear to be semantic.

## Provider contract

Authenticated event portal documents POST `https://api-3cf4b59f.bharatgen.com/v1/embeddings`, `Authorization: Bearer $PARAM_API_KEY`, model `param2-embedding`, and `input` as a string or array of strings with an embedding vector per input. The client sends a descriptive `BharatIPO/1.0` User-Agent after the default Python signature received Cloudflare error 1010. A real client test verified a finite normalized 2,048-dimensional result. No undocumented query-instruction field is sent. Redirects are disabled. There is one request per semantic user ask and no hidden retry. Offline indexing makes one single-input request per approved passage.


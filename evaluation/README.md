# Evaluation

Keep development examples separate from held-out cases. Record actual query text, requested language, mode, retrieved evidence IDs, expected evidence IDs, output, citation check, numerical check, latency, call count, status and evaluator notes. Never commit a key, raw authorization header or fabricated result. Keyword and semantic baselines use identical approved passages and user queries. Report denominators, errors and tested languages.

## Current runs

- `retrieval-development_pilot-results.json` records 15 English, Hindi and Hinglish questions used while iterating on intent rules. Semantic Recall@3 was 0.84 and keyword Recall@3 was 0.68. This is a development set, not a held-out result.
- `retrieval-heldout-results.json` records a separate 9-question run. Semantic Recall@3 was 0.8222 versus 0.6889 for keyword search. Semantic Hit@1 and MRR@3 were slightly below keyword. This small sample does not establish a general semantic-search advantage.
- `multilingual-exploration-v1-results.json` records 12 Marathi, Gujarati, Tamil and Bengali queries. Semantic Recall@3 was 0.7333 versus 0.4167 for keyword search. This exploratory set informed deterministic topic-hint changes, so it is development evidence rather than held out.
- `multilingual-exploration-v2-results.json` records five fresh questions in each of those four languages. Across 20 queries, semantic Recall@3 was 0.83, Hit@1 was 0.80 and MRR@3 was 0.85. Keyword search scored 0.15 on each measure. All 20 responses had valid source citations. The sample is small, the wording and labels have not been checked by native speakers, and no claim is made about localized answer summaries.
- `negative-results-v1.json` records five guardrail controls. All five refused, abstained or returned related evidence without a direct answer. The control sample is too small to claim broad abstention performance.

These runs compare the complete semantic and keyword product modes. Both share deterministic topic, subject, year, basis and evidence-scope filters. The reported differences therefore do not isolate the embedding model from those shared rules.

The curated summary wording was revised after the recorded retrieval runs. The metrics measure evidence retrieval and citation behavior, not the readability or correctness of the updated answer copy.

The policy’s `content_hash` records the full corpus snapshot at calibration time. Its `passage_hash` binds the thresholds to the ordered evidence passage IDs and text hashes, so a copy-only edit can reuse calibration while a passage change fails closed.

The semantic answer policy is in `../data/retrieval-policy.json`. Thresholds were selected using the 15-query development set, then the separate held-out set was run without changing those thresholds. Similarity is a ranking score, not a probability. Hindi and Hinglish retrieval were tested. Their summaries are owner-approved in the current release but have not had separate native-speaker validation; retrieval metrics do not assess the readability or correctness of localized summary copy. Historical result files retain the release state recorded when each run was made.

`provider-smoke-after-original-cutoff.json` records a single successful Param 2 request at 6:50 PM IST on 17 December 2026. The vector had 2,048 dimensions and unit norm. The event's revised API expiry is unknown, so this is point-in-time connectivity evidence only. The smoke record and run ledger contain no credential or embedding values.

`ui-smoke-2026-12-17.json` records an end-to-end Tamil query in the live application. It used one Param 2 request, displayed related evidence from PDF page 397 and opened the source panel. The selected response locale was English because only English summary groups are approved. The separate language review packet is outside the active release.

`run-ledger.json` is the cumulative request inventory. It records 107 HTTP attempts, with 105 successes and two early Cloudflare failures before the User-Agent fix. No key, vector or raw authorization value is stored. Runtime semantic search makes one request per query and does not retry.

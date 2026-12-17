# BharatIPO contributor rules

This repository implements an independent BharatGen Embeddathon product. Work only in assigned files. The integration lead owns architecture, contracts, dependency changes, `src/bharatipo/`, root files, integration, acceptance and release. Public publication and submission stay with the owner.

## Product and compliance

- Param 2 Embedding is the only AI model that may execute in the product. No generation, translation, OCR, alternate embeddings, model classifiers or rerankers.
- Send requests only through `src/bharatipo/provider.py` to the verified HTTPS event endpoint, with TLS verification on and redirects off. No key in client code, output, logs, repository or chat. Live API calls require an operator-configured ignored `.env` and an agreed budget.
- Every financial fact must carry issuer/entity, source version, date or period, basis, raw unit and page citation. Unverified fields remain absent. Do not infer zero or mix fresh proceeds, OFS, offer net and issuer net proceeds.
- Never advise whether to invest, forecast listing price, include GMP or imply historical offers are open.
- Hindi/Hinglish and other localized claims must be reviewed. Mark draft content and keep it out of the user-facing release.
- Do not copy IPOEasy, Disclosure Day, SMRware or unrelated project code or data.

## Engineering

- Use the approved Python/FastAPI/Jinja/SQLite/NumPy/HTTPX stack. Keep interfaces small and JSON contracts in `docs/contracts.md` authoritative. Only the lead may change shared contracts.
- Builders must follow their path ownership and must not revert other contributors' edits. Put local documents, SQLite files, embeddings, keys, logs and other generated/private artifacts in ignored paths.
- No background egress, provider retries or hidden model calls. Record actual call counts and failures in the evaluation ledger.
- Preserve a runnable baseline. Use semantic mode only when the real event contract has passed validation. Clearly label keyword-only and historical source-only modes.
- Test with `python -m pytest`; report exact commands and results. Never invent evaluation results.


# Sources and credits

## Filing source

- Swiggy Limited, prospectus dated 8 November 2024. The app links to the [official SEBI filing record](https://www.sebi.gov.in/filings/public-issues/nov-2024/swiggy-limited-prospectus_88320.html) and [prospectus PDF](https://www.sebi.gov.in/sebi_data/attachdocs/nov-2024/1731315962150.pdf).
- The public filing remains hosted by SEBI and is not redistributed by this repository.
- Search passages are reviewed paraphrases. Each active financial fact includes a source passage, page, basis, period and applicable qualifier.

## Product assets

The HTML, CSS, JavaScript, CSS-only artwork and screenshots were made for BharatIPO. The product includes no downloaded font, icon, photograph or illustration assets. The interface uses system font stacks.

## Software dependencies

The exact pinned Python dependencies are listed in `../requirements.txt`. The runtime uses FastAPI, Uvicorn, Jinja2, HTTPX, NumPy, Pydantic and python-dotenv. Pytest is used for the offline test suite. The runtime does not parse PDFs or run OCR.

## AI model

BharatGen Param 2 Embedding is the only model used by the product. The client calls the verified embeddings endpoint. There is no generation, translation, OCR, secondary embedding, reranking or hidden model request.

# AppMixo Kubernetes Documentation RAG

A small RAG service that scrapes the supplied Kubernetes v1.33 pages, extracts structured content, indexes it in ChromaDB, answers questions strictly from retrieved excerpts with source references, and refuses uncovered or out-of-scope questions.

## Stack and rationale

- **Python 3.11 and FastAPI:** Typed HTTP API (`POST /ask`, `GET /health`), Pydantic validation, and clean OpenAPI docs (`/docs`).
- **Requests + BeautifulSoup/lxml:** Lightweight HTML collection and structured extraction (`robots.txt`, rate limiting, local caching).
- **Sentence Transformers (`all-MiniLM-L6-v2`):** Fast local CPU embeddings with zero embedding API cost; normalized vectors with cosine distance in ChromaDB.
- **ChromaDB:** Persistent local vector store (`./storage/chroma`) with metadata filtering and `content_hash`-based idempotent replacement.
- **OpenAI SDK (`OPENAI_BASE_URL` optional):** Grounded answer generation compatible with both official OpenAI (`gpt-4o-mini`) and OpenAI-compatible endpoints such as OpenRouter (`https://openrouter.ai/api/v1` with `openrouter/free`).
- **Streamlit:** Thin UI client that calls `POST /ask` and renders answers, sources, refusals, and sanitized errors without duplicating RAG logic.

## Setup

Requires **Python 3.11** (prebuilt wheels for `lxml` and vector dependencies).

```bash
git clone https://github.com/krishinavadiya/Appmixo-Assesment.git
cd Appmixo-Assesment
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `OPENAI_API_KEY`. The embedding model downloads on first use.

- **Using OpenRouter (free tier):** Set `OPENAI_BASE_URL=https://openrouter.ai/api/v1`, `OPENAI_MODEL=openrouter/free`, and your OpenRouter `OPENAI_API_KEY`.

## Run

```bash
python -m app.scraper.scraper
python -m app.ingestion.indexer
uvicorn app.main:app --reload
```

Open `http://localhost:8000/docs`. In another terminal run:

```bash
streamlit run frontend/streamlit_app.py
```

### Run with Docker (single container: API + UI)

```bash
docker build -t appmixo-rag .
docker run --rm --env-file .env -p 8000:8000 -p 8501:8501 appmixo-rag
```

- FastAPI docs: `http://localhost:8000/docs`
- Streamlit UI: `http://localhost:8501`

## API

`POST /ask` with `{"question":"What is a Kubernetes Pod?"}`. Response fields: `answer`, `refused`, `refusal_reason`, and `sources` (`page`, `section`, `url`).

- **422 Unprocessable Entity:** Invalid or whitespace-only input (`< 3` or `> 2000` characters).
- **503 Service Unavailable:** Sanitized error when the LLM or ChromaDB dependency is unavailable (internal details are logged server-side, never leaked to clients).
- **500 Internal Server Error:** Unexpected failures.
- **`GET /health`:** Basic health check.

## Data handling and indexing

- URL fragments are removed and trailing slashes normalized (`13` input URLs → `12` canonical URLs; the `404` URL is logged and skipped → `11` extracted documents).
- `robots.txt` is checked before uncached requests, and `REQUEST_DELAY_SECONDS` rate-limits requests.
- Raw HTML is cached under `data/cache/` so repeat runs do not refetch pages. Remove `data/cache/` to force a refresh.
- Extracted JSON (`data/scraped/`) strips page clutter (`.k8s-deprecation-warning` version banners, `#pre-footer` feedback prompts, navigation, sidebars) while keeping section headings, text, lists, tables, `.alert` / `blockquote` notes, and exact `<pre>` code blocks (`171` code blocks, `53` notes, `73` lists, `2` tables, `637` text blocks).
- Chunks carry `source_url`, `page_title`, `heading`, and `content_hash`. Code blocks are atomic and never split across chunks.
- Deterministic chunk IDs plus per-page `content_hash` make indexing idempotent (`224` chunks total; re-running reports `added: 0, unchanged: 224`).

## Evaluation

Edit `evaluation/questions.json` to add examples, then run:

```bash
python -m evaluation.evaluate
```

Latest run on `evaluation/questions.json` (`15` questions: `10` in-scope across Pods, Deployments, Services, Probes, ConfigMaps, and Secrets + `5` out-of-scope/unindexed negatives including Helm, Argo CD, and Istio) with `TOP_K=5`, `MAX_DISTANCE=0.65`and `all-MiniLM-L6-v2`:

- **Retrieval/source accuracy:** `10/10`
- **Correct refusals:** `5/5`
- **Failures:** `0`

*(Note: These cases are a self-curated evaluation set, not an unseen external benchmark)*

## Tests

```bash
pytest -q
```

Verified locally: `15 passed` covering URL canonicalization, HTML clutter/alert extraction, atomic code chunking, OpenAI/OpenRouter `base_url` & error wrapping, two-stage LLM refusal + cited source filtering, FastAPI `/ask` validation/sanitized error codes, and Docker launcher lifecycle (with LLM/Chroma/subprocess calls mocked).

## What broke and how it was fixed

- **Kubernetes banner/feedback clutter & missing callout notes:** Initial scrapes included the v1.33 deprecation banner and Feedback footer and missed `.alert` callout notes (`0` notes extracted). Updated `app/scraper/scraper.py` to strip `.k8s-deprecation-warning` and `#pre-footer`, and extract `.alert` callouts cleanly as `note` blocks while preserving nested `<pre>` blocks as atomic `code` blocks (reducing total chunks from `264` to `224` clean chunks).
- **In-domain unindexed false negatives:** Kubernetes-adjacent questions (e.g., Helm, Argo CD, Istio) scored `0.47–0.51` cosine distance and passed `MAX_DISTANCE=0.65`. Added second-stage LLM refusal detection and cited-source filtering in `app/services/rag_service.py` so `refused=True` and `sources=[]` when evidence is insufficient.

## Limitations and next improvements

- **Embedding context limit:** `all-MiniLM-L6-v2` truncates inputs past `256` tokens, whereas `chunker.py` permits up to `1800` chars and larger atomic code blocks; upgrading to `BAAI/bge-small-en-v1.5` (`512` tokens) or `text-embedding-3-small` (`8191` tokens) and aligning chunk size would preserve long YAML blocks.
- **Dense-only retrieval:** Adding hybrid BM25 + dense fusion (RRF) and a cross-encoder reranker would improve exact matching on Kubernetes field names and `kubectl` flags.
- **Refusal calibration:** Vector distance is only a first-pass filter; evaluate on a held-out benchmark with Recall@k, MRR, and claim-level faithfulness checks.
- **Cache freshness:** `data/cache/` avoids repeat downloads but doesn't check remote updates; add `ETag`/`Last-Modified` conditional requests for production.    
# Pandora Knowledge Guardian — Ingestion Stage

This repository implements the first, source-normalization stage of Pandora Knowledge Guardian. It recursively reads environmental knowledge sources, preserves citation-relevant structure and scientific notation, validates every emitted record, detects exact duplicate files, and writes UTF-8 intermediate data plus a detailed run report.

This stage does **not** implement final RAG chunking, embeddings, a vector database, retrieval, an LLM, an API, or a frontend.

## Supported sources

- PDF via PyMuPDF, with one-based page numbers and per-page extraction
- DOCX via python-docx, with nearest-heading context, lists, and ordered tables
- TXT, with UTF-8-first decoding and a controlled Windows-1252 fallback
- CSV via pandas, with columns, missing values, and physical source row numbers

Unsupported files are reported without stopping the rest of a directory run. Exact duplicate content is identified by SHA-256 and ingested only once.

## Environment setup

Python 3.11 or newer is required.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks local activation scripts, use the virtual-environment interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Unix-like terminals

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run ingestion

Place source files anywhere under `data/raw/`. The scan is recursive.

Windows PowerShell:

```powershell
python .\scripts\ingest.py --sample-size 3
```

Unix-like terminals:

```bash
python scripts/ingest.py --sample-size 3
```

Available arguments are `--input-dir`, `--output-dir`, `--rejected-dir`, `--sample-size`, and `--verbose`. Defaults use `data/raw`, `data/processed`, and `data/rejected` in this project. A failed supported source is copied to the rejected directory without overwriting an existing file; an individual failure does not make the complete run fail.

Successful normalized records are written to:

- `data/processed/documents.jsonl`
- `data/processed/ingestion_report.json`

Each JSONL line conforms to the common `DocumentRecord` schema. The report includes per-file status, dimensions, warnings, extraction totals, timing, and lightweight counts for relevant environmental terms.

## Run tests

Windows PowerShell:

```powershell
python -m pytest
```

Unix-like terminals:

```bash
python -m pytest
```

The tests generate small PDF, DOCX, TXT, and CSV fixtures; they do not depend on the real knowledge-base PDF.

## Known limitations

PyMuPDF extracts the text layer only. Image-only or heavily scanned PDF pages are flagged as empty or suspicious and may require OCR in a later stage. DOCX pagination is intentionally not inferred because the file format does not store stable rendered page boundaries. CSV values are not assigned scientific units unless those units already appear in source column names or content.

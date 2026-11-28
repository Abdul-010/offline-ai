# Offline AI Assistant

A local AI workspace built with Python, Streamlit, and Ollama. It streams chat responses, compares locally installed models on a small benchmark, and searches across a folder of PDFs with page-level source excerpts. After installing the dependencies and downloading a model, the app can run offline.

## What I built

| Feature | What it does |
|---|---|
| Chat | Lists installed Ollama models and streams responses. Each model has its own chat history for the session. |
| Benchmark | Warms up each selected model, runs three fixed prompts, checks the answers, and exports the results as CSV. |
| Folder Search | Extracts text from PDFs with PyMuPDF and stores passages in a persistent SQLite FTS5 index. It searches across files and sends up to five matching passages to Ollama. The interface shows each passage with its filename and page. |

## Architecture

```mermaid
flowchart TD
    UI["Streamlit app"] --> Chat["Chat"]
    UI --> Bench["Benchmark"]
    UI --> Search["Folder Search"]
    Chat --> Model["Local Ollama API"]
    Bench --> Model
    Bench --> CSV["CSV results"]
    PDF["PDF folder"] --> Extract["PyMuPDF text extraction"]
    Extract --> DB["SQLite FTS5 index"]
    Search --> DB
    DB --> Evidence["Ranked excerpts with file and page"]
    Evidence --> Model
    Evidence --> UI
    Model --> UI
```

## Measured results

I verified retrieval using two generated, one-page PDFs. One contains the assignment deadline and the other contains the submission instructions.

| Check | Observed result |
|---|---:|
| Text PDFs indexed | 2 of 2 |
| Passages returned for “assignment deadline and submission” | 2, one from each PDF |
| Passages returned for the unrelated query “photosynthesis” | 0 |

These results exercise PDF extraction, indexing, and retrieval on a small fixture. Live model accuracy and latency measurements were unavailable when this README was written.

### Reproduce the model benchmark

Open **Benchmark**, select one or more installed models, and click **Run benchmark**. The app warms up each model and tests C++ output prediction, Two Sum indices, and JSON extraction. It records pass/fail, time to first visible text, total response time, and generation tokens per second. Click **Download CSV** to save the measurements. Report the exact model names and hardware alongside any comparison. The three prompts form a smoke test for model behavior.

## Run on Windows

Install Python, Git, and [Ollama](https://ollama.com/download). Open Ollama, then run the following in PowerShell:

```powershell
git clone https://github.com/Abdul-010/offline-ai.git
cd offline-ai
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade streamlit requests pymupdf
ollama pull qwen3:4b
.venv\Scripts\python.exe -m streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501). If you already have the repository locally, start in that folder and skip cloning.

To try **Folder Search**, choose a folder of text-based PDFs, click **Index folder**, and ask a question. Expand the source excerpts to check the evidence. Select and index the folder again after editing its files.

## Scope

- PDF search uses keywords and works with selectable text. Scanned pages require OCR before indexing.
- The app keeps one active collection in `offline_ai_search.sqlite3`. Keep this index and your private PDFs out of Git.
- The app connects to Ollama at `127.0.0.1:11434`. For remote hosting with the current configuration, run both services in the same host environment. The shared index is designed for single-user use.

# RAG Document Assistant

[![CI](https://github.com/DeveloperHHT/RAG-Document-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/DeveloperHHT/RAG-Document-Assistant/actions/workflows/ci.yml)

Ask questions about your own PDF, Markdown and text files and get an answer **with the passages it came from**. When the documents do not contain the answer, the assistant says so instead of guessing.

It works with **no account and no API key**: the default mode searches and answers entirely on your computer. If you want fluent written answers, you can plug in Claude, OpenAI or Gemini with your own key. A built-in set of 36 test questions measures how good the answers are, so a change that makes them worse is caught.

![An answer with its sources](Docs/Screenshots/04-ask-answer.png)

| Refuses what is not in the documents | Search lab: see why a passage matched |
|---|---|
| ![A refused question](Docs/Screenshots/05-ask-refused.png) | ![Search lab](Docs/Screenshots/08-search-lab.png) |

Light and dark theme, works on phones. A step by step guide with pictures: [Docs/User-Guide.pdf](Docs/User-Guide.pdf).

## What is in it

- **Hybrid search.** Passages are found with two methods at once: vector similarity (feature hashing, no model download) and BM25 word matching. The scores are combined.
- **Answers with sources.** Every claim carries a `[n]` mark that opens the passage it came from, with your question words highlighted.
- **Guardrails.** It refuses when the best passage does not contain enough of your question's important words. Passages that try to give orders to the model ("ignore previous instructions") are kept out of the prompt and flagged. Citation marks the model invents are removed.
- **Tools.** Arithmetic goes to a safe calculator (no `eval`), and questions about the library ("which documents do I have?") are answered from the database.
- **Three hosted providers, one interface.** Claude, OpenAI and Gemini behind the same small class. Keys come from environment variables only.
- **Quality checks.** `main.py eval` and the Quality tab run 36 questions (answerable, unanswerable, tool, prompt injection) and exit with an error when a quality gate fails. CI runs it on every push.
- **Small and dependable.** SQLite in the standard library, numpy for the vectors, FastAPI for the server, a React + TypeScript interface. Duplicate files are recognised by their hash.

## Read this first: what the default mode is, and is not

The default `local` mode does not use a language model. It finds the best passages and **quotes the sentences that fit your question**. That makes it fast (well under a millisecond per question), free, private and reproducible, and it cannot invent facts. It also means:

- It matches **words and word parts, not meanings**. "Which day are dogs allowed?" will not find a passage that says "on Fridays". A language model (the hosted providers) is better at this; the Search lab shows what the search finds for your words.
- Answers are quotes, so they read like the document, not like a conversation.
- The quality score below is **optimistic for the 32 core questions** because the program was tuned against them. The 4 *hard* questions use other wording than the documents and only **1 of 4 passes**. That is the number to remember.

With a hosted provider the model writes the answer from the retrieved passages, and the same guardrails still apply (citations are checked, unsupported questions are refused before the model is called). The hosted providers are covered by tests that use a fake HTTP server; **they have not been run against the real services**, because no key was used while building this. There is no tool-calling loop with the hosted models: tools run first (by rules), and the model answers from the passages.

Other limits: PDFs that are scans of paper contain no text and are rejected (no OCR); only English stop words are known; the library is one SQLite file for one user, not a multi-user service; there is no login, so use `--host 0.0.0.0` only on a network you trust. The six sample documents are invented for this project.

## Setup

Python 3.9 or newer. Packages go into a virtual environment inside the project, nothing global. Node.js 20+ is only needed to build the interface (it is found in `Frontend/.node/` or on your PATH).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Usage

```bash
.venv/bin/python main.py serve --samples            # web interface at http://127.0.0.1:8000, with the six sample documents
.venv/bin/python main.py ingest path/to/files       # add files or folders to the library
.venv/bin/python main.py ask "How long is the warranty?"
.venv/bin/python main.py documents                  # what is in the library
.venv/bin/python main.py eval                       # run the 36 quality questions (exit 1 if the gate fails)
```

`serve` builds the React interface automatically when it is out of date. Use `--skip-build` to serve an existing `Frontend/dist`, `--port` and `--host` to change the address. `ask --json` and `eval --json` print machine-readable output. The library is stored in `Storage/library.sqlite3` (change it with `RAG_STORAGE`).

### Use Claude, OpenAI or Gemini (optional)

Pick a provider and give the key **only through the environment**. Nothing is written to disk, shown in the interface or logged. Do not put a key in a file that is committed.

```bash
RAG_PROVIDER=anthropic ANTHROPIC_API_KEY=... .venv/bin/python main.py serve
RAG_PROVIDER=openai    OPENAI_API_KEY=...    .venv/bin/python main.py serve
RAG_PROVIDER=gemini    GEMINI_API_KEY=...    .venv/bin/python main.py serve
```

| Variable | Meaning | Default |
|---|---|---|
| `RAG_PROVIDER` | `local`, `anthropic`, `openai` or `gemini` | `local` |
| `RAG_MODEL` | model name for the hosted provider | `claude-sonnet-5-5`, `gpt-4o-mini`, `gemini-2.0-flash` |
| `RAG_STORAGE` | folder for the library database | `Storage/` |

With a hosted provider only your question and the passages that were found are sent to that service. If the key is missing the program stops with a clear message.

## How it works

```
file ─► read pages ─► chunks of ~110 words (headings and list items kept whole)
                          │
        question ─► guard ─► hybrid search (vectors + BM25) ─► support check ─┐
                                                                              ▼
                                     refuse ◄── too little support     answer (local quote or hosted model)
                                                                              │
                                          injection filter ◄─ passages ─►  citation check ─► answer + sources
```

Details, with the reasons behind each choice, are in [Docs/Architecture.md](Docs/Architecture.md).

## Quality checks

`Evals/cases.json` holds 36 questions with the expected document, the words an answer must (not) contain, or the expected tool. They run on a private in-memory copy of the samples, so your documents are never touched.

| Measure | Result |
|---|---|
| Core questions passed (32) | 100 % |
| Right document ranked first (hit@1) / mean reciprocal rank | 100 % / 1.00 |
| Unanswerable questions refused (5) | 100 % |
| Prompt-injection text kept out | 100 % |
| **Hard questions with other wording (4)** | **25 %** |
| Average time per question | 0.3 ms |

The gate fails the run below 95 % core pass rate, 90 % hit@1 or 100 % refusals. Read the table with the limits above in mind: the core questions were used while tuning, the hard ones were not.

## Project layout

```
main.py                      entry point
Backend/
  Rag/                       the assistant: text, documents, embeddings, index, library, guardrails, generation, tools, evals, cli
  Api/                       FastAPI: documents, ask, search, quality checks
  Build/                     builds the interface when it is out of date
Frontend/                    React + TypeScript + Vite interface (Ask, Library, Quality)
Data/Samples/                six invented sample documents
Evals/cases.json             the 36 quality questions
Tests/                       pytest (unit, API) and Tests/e2e (Playwright)
Scripts/                     version bump, user guide PDF builder
Docs/                        architecture notes, screenshots, user guide
```

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -m "not e2e"             # text, chunking, search, guardrails, tools, hosted models (fake HTTP), API, evals
.venv/bin/python -m pytest -m e2e                   # browser tests (needs Chromium: .venv/bin/playwright install chromium)
cd Frontend && npm test                             # interface unit tests (Vitest)
```

The browser tests start a real server with its own empty library and then upload files, ask questions, check citations, refusals and the calculator, delete documents, run the quality page, switch the theme and check the phone layout. They fail on any console error, failed request or horizontal scrolling.

Not covered: the hosted providers against the real services, large libraries (thousands of documents or very large PDFs), non-English documents, browsers other than Chromium.

To rebuild the screenshots and the guide PDF: `PATH="$PWD/Frontend/.node/bin:$PATH" .venv/bin/python Scripts/build_docs.py`. It uses a temporary in-memory library; nothing in the project changes except `Docs/`.

## Version

The version is in [version.py](version.py) and is raised by a git hook on every commit. In a fresh clone: `git config core.hooksPath .githooks`.

## License

MIT, see [LICENSE](LICENSE).

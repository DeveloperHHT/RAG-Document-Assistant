# Architecture notes

These notes explain why the program is built the way it is, and where it is weak.

## Reading and chunking

`documents.py` reads Markdown, text and PDF (pypdf) into pages, then cuts them into chunks of at most 110 words made of **whole lines**: headings, list items and paragraphs are never cut in the middle. A heading is stored as the chunk's `section` and stays with the lines under it; a new heading starts a new chunk. Neighbouring chunks overlap by up to 25 words (whole lines) so that an answer on a boundary is not lost. Fixed-size splitting by characters was tried first and produced heading-only chunks and broken lists, which is why it was replaced.

## Embeddings without a model

`HashingEmbedder` turns text into a 1024-dimensional vector with the hashing trick: stemmed words, word pairs and character trigrams (weighted 0.35) are hashed with CRC32 into signed buckets, scaled sublinearly by count and normalised. It needs no download and no network, is deterministic, and finds near-spelling matches ("descale" ~ "descaling"). It does **not** know that "dog" and "pet" are related; that needs a learned model. The embedder's name and size are stored in the database; changing them clears the library so that vectors of two kinds are never mixed.

## Hybrid scoring

Each passage gets `0.5 × cosine + 0.5 × bm25 / max_bm25`. BM25 is computed in `index.py` over the stemmed words of all chunks. Vectors alone rank loosely; BM25 alone misses spelling variants; together they were better on the evaluation set than either one.

## Deciding when to refuse

A question has *important words* (stop words removed, stemmed). Each word weighs its inverse document frequency; a word that appears in no document weighs more (a question about a "battery" must not be answered by a passage that only shares "Nimbus Barista"). **Support** is the share of that weight found in the best passage. Below `min_support` (0.5), or with no word match at all, the assistant refuses and shows the closest passages. This is deliberately cautious: it prefers "not found" over a wrong answer, and so it also refuses some questions that use other wording than the documents (see the hard questions in the evaluation).

## Answers

`ExtractiveGenerator` (default) scores sentences of the best passages with the same IDF weights and keeps those close to the best one, in document order; list questions return the whole list; a sentence that begins with "It", "This" or "They" brings the sentence before it. It adds `[n]` marks itself. `HostedGenerator` classes send a fixed system prompt (answer only from the numbered passages, cite with `[n]`, say you cannot find it otherwise) and the passages to Claude, OpenAI or Gemini over `httpx`, and the answer then goes through the same citation check. Errors from a provider become a clear message (HTTP 502 in the API), never a stack trace, and never include the key.

## Guardrails

- Question: not empty, at most 1500 characters.
- Prompt injection: retrieved passages matching patterns such as "ignore previous instructions" or "you are now" are removed from the prompt and listed as a warning. A planted sample document tests this.
- Citations: marks that point to a passage that was not provided are removed; an answer without any valid citation is flagged "No source cited".
- Tools run by rules *before* generation and are skipped when the user limits the search to chosen documents. The calculator parses the expression with `ast` and allows only numbers and arithmetic operators.

## Evaluation

`evals.py` runs `Evals/cases.json` against a private in-memory library of the samples. Case kinds: `answerable` (expected document and words), `unanswerable` (must be refused), `tool` and `injection` (planted text must not appear in the answer or the sources). Tier `core` cases were used while tuning; tier `hard` cases use other wording and show the real weakness. The gate is `core ≥ 95 %`, `hit@1 ≥ 90 %`, `refusals = 100 %`.

## Interface and API

The FastAPI app serves the built React interface and a JSON API (`/api/status`, `/api/documents`, `/api/ask`, `/api/search`, `/api/evals`). Uploads are limited to 15 MB per file and 200 documents. Unknown addresses fall back to the app so that links like `/library` can be reloaded; the file server rejects paths that leave the build folder. The conversation lives in the browser; the server keeps no chat state, the last answers are sent back as `history`.

## Known weak spots

- Meaning is not understood in the default mode (synonyms, paraphrase). A hosted model or a learned embedding would help.
- The answer cut-off is a tuned constant; one extra, less relevant sentence still appears in some answers.
- Retrieval is exact (a full matrix product): fast for thousands of passages, not for millions.
- No OCR, no tables from PDFs, English only.

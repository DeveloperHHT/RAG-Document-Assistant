# RAG Document Assistant User Guide

RAG Document Assistant answers questions about your own documents. You add PDF, Markdown or text files, ask in plain English, and every answer comes with the passages it was built from. When the documents do not contain the answer, it says so instead of guessing. It runs on your own computer; with the default settings no text is sent anywhere and no account or key is needed. To install and start it see the [README](../README.md).

> The screenshots in this document are taken automatically from the real program. The PDF is rebuilt with `Scripts/build_docs.py`.

## Starting the program

Open a terminal in the project folder and run `.venv/bin/python main.py serve --samples`. The first start builds the interface, which takes a few seconds. Then open the address it prints, normally `http://127.0.0.1:8000`, in a browser. Stop the program with Ctrl+C in the terminal.

The page has three tabs at the top (at the bottom on a phone): **Ask**, **Library** and **Quality**. The round button on the right switches between the light and the dark theme. The small badge next to it shows which answering method is active; by default it is **Local answers**.

> **Important:** The six sample documents are invented for this project (a coffee machine manual, a leave policy, a bike guide and so on). They exist so that you can try everything at once. They are not real company documents.

## Add your documents

Open the **Library** tab. It is empty the first time, unless you started with `--samples`.

![The empty library](Screenshots/01-library-empty.png)

Drop files on the dashed area or press **Choose files**. PDF, Markdown (`.md`) and text (`.txt`) files work, up to 15 MB each. A document is split into short passages, and each passage is stored so that it can be found quickly. The page reports what was added. A file that is already in the library (even under another name) is recognised and skipped. **Load sample documents** adds the six examples.

![A library with the samples and one uploaded note](Screenshots/02-library-filled.png)

> **Note:** Only text is read. A PDF that is a scan of paper contains no text, so the program tells you it found none; there is no character recognition (OCR).

### Look inside a document

**Passages** opens the list of passages a document was split into. This is exactly what the assistant can find and quote.

![The passages of a document](Screenshots/07-passages.png)

The trash button deletes a document after a second click on **Really delete?**. **Remove the samples** deletes only the six examples and leaves your own files alone.

### Try the search

At the bottom of the Library there is a **Search lab**. Type any words and see which passages come up and why: three small bars show how well a passage matches by meaning (vectors), by exact words, and how many of your important words it contains. It is useful to understand an answer, or to see why a question is refused.

![The search lab](Screenshots/08-search-lab.png)

## Ask a question

Open the **Ask** tab. Press one of the example questions or type your own and press Enter (Shift+Enter starts a new line).

![The Ask tab before the first question](Screenshots/03-ask-empty.png)

### Read an answer

An answer shows a green badge when it cites its sources. The small numbered marks in the text point to the passages below it. Press a mark to open that passage; the words of your question are highlighted in it. **Used** means the answer was built from that passage, **Also read** means it was found but not needed.

![An answer with its sources](Screenshots/04-ask-answer.png)

The answer is built from the passages themselves: with the default method it picks the sentences that best fit your question and quotes them. Check the source when it matters.

### When the documents do not say

If the documents do not contain the answer, the assistant refuses. It does not make something up. **The closest passages, which do not answer it** shows what it looked at, so you can see for yourself.

![A calculation and a refused question](Screenshots/05-ask-refused.png)

Arithmetic is answered by a built-in calculator, so the numbers are exact. Questions like "How many documents do I have?" are answered from the library itself.

> **Tip:** Use words that appear in your documents. The default method matches words and word parts, not meanings: "which day" will not find "Fridays". The Search lab shows what is found for your words.

### Search only some documents

The row above the text box limits the search. Pick one or more documents, or **All documents**. The conversation is kept while you move between tabs, and the **eraser** button empties it.

![Searching one document](Screenshots/06-ask-scope.png)

## Check the quality

Open the **Quality** tab and press **Run the quality checks**. 36 questions with known answers are asked about the sample documents, on a private copy, so your own documents are not touched. They check that answers are right and cited, that unknown things are refused, that the calculator is exact, and that text planted in a document cannot give orders to the assistant.

![The quality checks](Screenshots/09-quality.png)

The rings show the share that passed. A banner says whether the quality gate passed. The list below shows every question; press one to see the answer it got. The **Hard** questions use other wording than the documents and are expected to fail sometimes. That is on purpose, so the score is not flattering.

> **Important:** The easy questions were used while the program was being tuned, so their score is optimistic. The hard questions give a more honest picture.

## Phone and dark theme

The program works on a phone: the tabs move to the bottom and the text box stays in reach. The theme follows the system setting at first and remembers your choice after you press the round button.

![The end of an answer on a phone, above the text box and the tab bar](Screenshots/10-phone-answer.png)

The dark theme uses the same layout with calmer colours:

![An answer in the dark theme](Screenshots/11-dark-theme.png)

## Use a hosted language model (optional)

By default the answers are quoted from your passages, which needs no key. If you want fluent written answers, you can let a hosted model (Claude, OpenAI or Gemini) write them from the same passages. Set the provider and your own key as environment variables before starting, for example `RAG_PROVIDER=anthropic ANTHROPIC_API_KEY=... .venv/bin/python main.py serve`. The key is never stored in a file and never shown in the page. Only the question and the passages that were found are sent to that service. See the [README](../README.md) for the variables.

## When something goes wrong

| What you see | What it means |
|---|---|
| "Add documents first" | The library is empty. Add files or load the samples. |
| "I could not find this in the documents." | The passages do not support an answer. Try words from the document, or look at the closest passages. |
| An upload is rejected | The file is not PDF, Markdown or text, is larger than 15 MB, or has no readable text. The message names the file. |
| "Cannot reach the server" | The program in the terminal was stopped. Start it again. |
| A hosted model answers with an error | The key is missing or wrong, or the service is not reachable. Switch back to local answers by removing `RAG_PROVIDER`. |

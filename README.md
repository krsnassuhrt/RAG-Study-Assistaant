# RAG Study Assistant

A question-answering tool for my course PDFs. You ask a question and it answers from the documents, citing the file and page. It is built from scratch in Python, without LangChain or LlamaIndex, so each stage of the pipeline is visible.

## Status

- [x] Ingestion (PDF to chunks)
- [x] Embeddings and vector index
- [x] Retrieval evaluation (10-question test set)
- [x] Question answering with citations (command line)
- [ ] API and web page
- [ ] Deployment

## How it works

```
PDFs -> ingest.py -> chunks.json -> index.py -> index.faiss
                                                    |
question -> embed -> search top-8 chunks <----------+
                          |
                    ask.py: numbered sources + strict prompt -> LLM
                          |
                    answer with [n] citations + file/page sources
```

1. `ingest.py` extracts, cleans and chunks the PDFs.
2. `index.py` embeds every chunk and builds a FAISS index. It also provides `search(query, k)`.
3. `ask.py` retrieves the top chunks, asks an LLM to answer only from them, and prints the answer with the sources it cited.
4. `eval.py` checks retrieval against `test_questions.json`.

## Setup

Requires Python 3.10+ (developed on 3.13).

```bash
pip install -r requirements.txt
```

Put your PDFs in a `pdfs/` folder next to `ingest.py`. The PDFs and the generated files (`chunks.json`, `index.faiss`) are not in the repo.

The first run of `index.py` downloads the embedding model (about 90 MB).

`ask.py` needs an API key for an OpenAI-compatible LLM endpoint. It is set up for Groq's free tier. Set the key as an environment variable, never in the code:

```powershell
$env:GROQ_API_KEY="your-key"      # PowerShell, lasts for that terminal session
```

Model names on free tiers change. If you get a `model_not_found` error, list the models your account can use and update `MODEL` in `ask.py`.

## Usage

```bash
python ingest.py                      # PDFs -> chunks.json
python index.py                       # chunks.json -> index.faiss, then runs a sample query
python eval.py                        # checks retrieval against test_questions.json
python ask.py "your question here"    # answer with citations
```

Re-run `ingest.py` and then `index.py` whenever the PDFs change, because chunk ids must line up with the vectors in the index.

## Ingestion (`ingest.py`)

### What it does

Reads every PDF in `pdfs/`, extracts the text page by page, removes repeated headers and footers, fixes hyphenated line breaks, splits each page into overlapping chunks, and writes them all to `chunks.json`.

### Output format

Each chunk is one entry in `chunks.json`:

```json
{
  "file": "7.3.pdf",
  "page": 2,
  "chunk_id": 41,
  "text": "3.3 Renewable Energy Transition The transition from fossil fuel-based energy systems to renewable energy sources is a cornerstone of climate change mitigation. Renewable energy technologies harness naturally replenishing resources and significantly reduce carbon emissions. Solar energy utilizes photovoltaic cells and concentrated solar power systems to convert sunlight into electricity. Wind energy, both onshore and offshore, has emerged as a cost-effective and scalable solution for large-scale power generation. Hydropower remains one of the most established renewable sources, offering reliable energy through large dams and small-scale hydro projects. Bioenergy, derived from biomass and biofuels, provides versatile energy solutions but requires careful management to avoid land-use"
}
```

`file` and `page` stay attached to every chunk so that answers can cite their source.

### Design choices

- **Page-by-page extraction.** Each page is processed on its own so every chunk has an exact page number for citations. The trade-off is that chunks never cross page boundaries.
- **800-character chunks with 120 characters of overlap.** Overlap means a sentence that falls at the edge of one chunk still appears whole in the next, so retrieval does not lose it. These are starting values, to be tuned against the test set.
- **Cuts at spaces, starts at whole words.** Chunks end at the last space in the window and the next chunk starts at a word boundary, so words are never split in half.
- **Header and footer removal.** For PDFs with 4 or more pages, `find_repeated` looks at the first and last 3 lines of each page, replaces digits with `#` (so "Page 7" and "Page 8" match), and removes any line that appears on at least half the pages. Lines that are only a page number are also removed.
- **Cleaning order.** Repeated lines are removed first, then hyphenated line breaks are joined, then whitespace is collapsed. Whitespace goes last because it removes the newlines the earlier steps rely on.

## Embeddings and search (`index.py`)

### What it does

Embeds every chunk with `sentence-transformers` (`all-MiniLM-L6-v2`), stores the vectors in a FAISS `IndexFlatIP` index, and saves it to `index.faiss`. `search(query, k)` embeds the question the same way and returns the top-k chunks with their similarity scores.

### Design choices

- **Normalised vectors with an inner-product index.** With unit-length vectors, the inner product equals cosine similarity. Both the chunks and the query are normalised, because normalising only one side gives wrong rankings without any error.
- **Exact search (`IndexFlatIP`).** At this size (91 chunks) exact search is instant, and it avoids the accuracy trade-offs of approximate indexes.
- **Small CPU-friendly model.** `all-MiniLM-L6-v2` runs on a laptop CPU and keeps the deployed image small.

## Evaluation (`eval.py`)

`test_questions.json` holds 10 questions written in different words from the source text, each with the file and page where the answer lives. 6 are answered in running text and 4 in tables. A question passes if the correct file and page appear in the top 5 results.

| Metric | Result |
|---|---|
| Correct page in top 5 | 10 / 10 |
| Correct page at rank 1 | 9 / 10 |
| Average rank of the correct page | 1.2 |

The one question that did not rank first (rank 3) never names the Kyoto Protocol. It asks about "the first legally binding climate treaty", so retrieval has to connect the description to the text.

The test set is small and the corpus is only 91 chunks, so a perfect score here does not mean retrieval is solved. I re-run `eval.py` after every change to the pipeline and watch the average rank, not just the pass count.

## Question answering (`ask.py`)

### What it does

Retrieves the top 8 chunks, numbers them as `[1]`, `[2]`, and so on, and sends them with the question to an LLM (`openai/gpt-oss-120b` on Groq's free tier, through the OpenAI-compatible API). The model must answer only from those sources and cite them. The script then prints the answer and only the sources the answer actually cites.

### Example

```
$ python ask.py "How often does the Paris Agreement review collective progress?"

The Paris Agreement's Global Stocktake evaluates collective progress every five years [1].

Sources:
[1] 7.4.pdf, p.5 (score 0.511)
```

An off-topic question is refused and prints no sources:

```
$ python ask.py "What is the capital of France?"

I could not find this in the provided material.
```

### Design choices

- **Strict system prompt.** The model must cite every sentence, add no facts from outside the sources, say which part of a question is not covered, and reply with one fixed refusal sentence when the sources do not contain the answer.
- **8 chunks instead of 4.** On a comparison question (Kyoto Protocol vs Paris Agreement), 4 chunks were almost all about Kyoto, and the model filled the Paris side from its own knowledge. Retrieving 8 brought in the Paris chunks and the unsupported claim disappeared.
- **Temperature 0 and a larger token budget.** Temperature 0 keeps answers stable for testing. The model is a reasoning model, so the budget leaves room for its thinking tokens before the answer.
- **Only a very low score guard.** Similarity scores do not separate in-scope from off-topic questions well: short "What is X?" questions in scope scored about 0.24, while an off-topic question scored about 0.26. So the guard is set low (0.15) and only skips obvious nonsense. The LLM does the refusing.
- **Only cited sources are printed**, with numbers that match the citations in the answer. Refusals print no sources.

## Known limitations

- Tables are flattened into one line of text, so table rows are hard to read in a chunk. Retrieval handled the 4 table questions in the test set, but answers that depend on reading a table row may still be messy.
- A table caption can end up in a different chunk from its table.
- Scanned PDFs with no text layer are not supported (no OCR).
- Chunks do not cross page boundaries, so a sentence that spans two pages is split.
- Joining hyphenated line breaks can glue together words that genuinely contain a hyphen.
- Retrieval is dense-only (no keyword search and no reranking), and it was evaluated on one course's 5 PDFs. Results on a larger or different corpus may be lower.
- Answers can occasionally include a small inference that no cited source states, mostly on comparison questions (for example, describing NDCs as "voluntary"). Planned fix: one search per side of a comparison, and a faithfulness check in the eval set.
- The LLM is on a free tier, so rate limits and available model names can change without notice.
- `search` reloads `chunks.json` and `index.faiss` on every call, which is fine for the command line but will be changed to load once at startup in the API.

## Next

Wrap `ask()` in a FastAPI backend with a `POST /ask` endpoint and a single HTML page, loading the model and index once at startup. After that: Docker and deployment, then real users and a larger evaluation set.
# RAG Study Assistant

A question-answering tool for my course PDFs. You ask a question and it answers from the documents, citing the file and page. It is built from scratch in Python, without LangChain or LlamaIndex, so each stage of the pipeline is visible.

## Status

- [x] Ingestion (PDF to chunks)
- [x] Embeddings and vector index
- [x] Retrieval evaluation (10-question test set)
- [ ] Question answering with citations
- [ ] API and web page
- [ ] Deployment

## How it works

```
PDFs -> ingest.py -> chunks.json -> index.py -> index.faiss
                                                    |
question -> embed -> search top-k chunks <----------+
```

1. `ingest.py` extracts, cleans and chunks the PDFs.
2. `index.py` embeds every chunk and builds a FAISS index. It also provides `search(query, k)`.
3. `eval.py` checks retrieval against `test_questions.json`.

## Setup

Requires Python 3.10+ (developed on 3.13).

```bash
pip install -r requirements.txt
```

Put your PDFs in a `pdfs/` folder next to `ingest.py`. The PDFs and the generated files (`chunks.json`, `index.faiss`) are not in the repo.

The first run of `index.py` downloads the embedding model (about 90 MB).

## Usage

```bash
python ingest.py     # PDFs -> chunks.json
python index.py      # chunks.json -> index.faiss, then runs a sample query
python eval.py       # checks retrieval against test_questions.json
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

## Known limitations

- Tables are flattened into one line of text, so table rows are hard to read in a chunk. Retrieval handled the 4 table questions in the test set, but answers that depend on reading a table row may still be messy.
- A table caption can end up in a different chunk from its table.
- Scanned PDFs with no text layer are not supported (no OCR).
- Chunks do not cross page boundaries, so a sentence that spans two pages is split.
- Joining hyphenated line breaks can glue together words that genuinely contain a hyphen.
- Retrieval is dense-only (no keyword search and no reranking), and it was evaluated on one course's 5 PDFs. Results on a larger or different corpus may be lower.
- `search` reloads `chunks.json` and `index.faiss` on every call, which is fine for testing but will be changed to load once at startup in the API.

## Next

Build `ask.py`: retrieve the top chunks, put them in a prompt as numbered sources, have an LLM answer using only those sources, and print the answer with file and page citations. The model should refuse when the answer is not in the documents.
# RAG Study Assistant

A question-answering tool for my course PDFs. You ask a question and it answers from the documents, citing the file and page. It is built from scratch in Python, without LangChain or LlamaIndex, so each stage of the pipeline is visible.

## Status

- [x] Ingestion (PDF to chunks)
- [ ] Embeddings and vector index
- [ ] Question answering with citations
- [ ] API and web page
- [ ] Deployment

## Setup

Requires Python 3.10+ (developed on 3.13).

```bash
pip install pymupdf
```

Put your PDFs in a `pdfs/` folder next to `ingest.py`.

## Ingestion (`ingest.py`)

### What it does

Reads every PDF in `pdfs/`, extracts the text page by page, removes repeated headers and footers, fixes hyphenated line breaks, splits each page into overlapping chunks, and writes them all to `chunks.json`.

### How to run

```bash
python ingest.py
```

It prints the number of chunks and 5 random samples, so you can check the output by eye.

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

`file` and `page` stay attached to every chunk so that answers can cite their source later.

### Design choices

- **Page-by-page extraction.** Each page is processed on its own so every chunk has an exact page number for citations. The trade-off is that chunks never cross page boundaries.
- **800-character chunks with 120 characters of overlap.** Overlap means a sentence that falls at the edge of one chunk still appears whole in the next, so retrieval does not lose it. These are starting values, to be tuned against a test set.
- **Cuts at spaces, starts at whole words.** Chunks end at the last space in the window and the next chunk starts at a word boundary, so words are never split in half.
- **Header and footer removal.** For PDFs with 4 or more pages, `find_repeated` looks at the first and last 3 lines of each page, replaces digits with `#` (so "Page 7" and "Page 8" match), and removes any line that appears on at least half the pages. Lines that are only a page number are also removed.
- **Cleaning order.** Repeated lines are removed first, then hyphenated line breaks are joined, then whitespace is collapsed. Whitespace goes last because it removes the newlines the earlier steps rely on.

### Results on my test set

- 5 PDFs (course notes) produced 91 chunks.
- Manual check of 5 random chunks: no split words, no repeated header text, page numbers matched the source pages.

### Known limitations

- Tables are flattened into one line of text, so table rows are hard to read in a chunk.
- A table caption can end up in a different chunk from its table.
- Scanned PDFs with no text layer are not supported (no OCR).
- Chunks do not cross page boundaries, so a sentence that spans two pages is split.
- Joining hyphenated line breaks can glue together words that genuinely contain a hyphen.

### Next

Embed the chunks with `sentence-transformers` and index them with FAISS, then check retrieval against a set of 10 test questions.

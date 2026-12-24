import pymupdf
import re
import os

def load_pdf(path) -> list[dict]:
    doc = pymupdf.open(path)
    name = os.path.basename(path)
    pages = []
    for i,page in enumerate(doc,start=1):
        pages.append({"file": name, "page": i, "text":page.get_text()})
    return pages

from collections import Counter

def normalize(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip().lower())

def find_repeated(pages, edge=3, min_ratio=0.5) -> set:
    counts = Counter()
    for p in pages:
        lines = [l for l in p["text"].splitlines() if l.strip()]
        edges = lines[:edge] + lines[-edge:]
        counts.update({normalize(l) for l in edges})
    return {l for l, c in counts.items() if c / len(pages) >= min_ratio}

def clean(text, repeated=frozenset())-> str:
    kept = []
    for line in text.splitlines():
        if normalize(line) in repeated:
            continue
        if re.fullmatch(r"\s*(page\s*)?\d+(\s*of\s*\d+)?\s*", line, re.I):
            continue
        kept.append(line)

    text = "\n".join(kept)

    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)

    text = " ".join(text.split())

    return text



def chunk(pages, size=800, overlap=120) ->list[dict] :
    chunks = []
    i = 0
    for page in pages:
        text = page["text"]
        start = 0
        while start < len(text):
            end = start + size
            piece = text[start:end]

            if end < len(text):
                cut = piece.rfind(" ")
                if cut > overlap :
                    end = start + cut

            piece = text[start:end].strip()
            if len(piece) > 0:
                chunks.append({
                    "file" : page["file"], "page" : page["page"], "chunk_id": i, "text" : piece
                })
                i+=1

            if end >= len(text):
                break

            new_start = max(end - overlap, start + 1)
            nxt = text.find(" ", new_start)
            if nxt != -1 and nxt < end:
                new_start = nxt + 1
            start = new_start

    return chunks

import json, glob, random

if __name__ == "__main__":
    all_chunks = []
    for path in glob.glob("pdfs/*.pdf"):
        pages = load_pdf(path)
        repeated = find_repeated(pages) if len(pages) >= 4 else set()
        for p in pages:
            p["text"] = clean(p["text"], repeated)
        all_chunks.extend(chunk(pages))

    for i, c in enumerate(all_chunks):
        c["chunk_id"] = i

    with open("chunks.json", "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=1)

    print(len(all_chunks), "chunks")
    for c in random.sample(all_chunks, min(5, len(all_chunks))):
        print(c["file"], "p.", c["page"], "|", c["text"][:200], "\n")
from sentence_transformers import SentenceTransformer
import faiss ,numpy as np , json

model = SentenceTransformer("all-MiniLM-L6-v2")

def build_index():
    with open("chunks.json", encoding="utf-8") as f:
        chunks = json.load(f)

    texts = [c["text"] for c in chunks]

    vectors = model.encode(texts,normalize_embeddings=True)
    vectors = np.asarray(vectors,dtype="float32")

    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)

    faiss.write_index(index,"index.faiss")

    print("indexed", len(chunks), "chunks")

def search(query,k=5):
    with open("chunks.json", encoding="utf-8") as f:
            chunks = json.load(f)

    index = faiss.read_index("index.faiss")

    query_embed = model.encode([query],normalize_embeddings=True)
    query_embed = np.asarray(query_embed,dtype="float32")

    scores, ids = index.search(query_embed,k)

    return [(float(s), chunks[i]) for s, i in zip(scores[0], ids[0]) if i != -1]

if __name__ == "__main__":
    build_index()
    for score, c in search("What is afforestation?"):
        print(round(float(score), 3), c["file"], "p.", c["page"], "|", c["text"][:120])

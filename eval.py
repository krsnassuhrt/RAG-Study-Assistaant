import json
from index import search

with open("test_questions.json", encoding="utf-8") as f:
    tests = json.load(f)

hits = 0
for t in tests:
    results = search(t["q"], k=5)
    rank = next((r for r, (_, c) in enumerate(results, 1)
             if c["file"] == t["file"] and c["page"] == t["page"]), None)
    found = rank is not None
    print("PASS" if found else "FAIL", f"(rank {rank})", "|", t["q"])
    hits += found
    if not found:
        for score, c in results[:3]:
            print("    got:", round(score, 3), c["file"], "p.", c["page"])

print(f"\n{hits}/{len(tests)} in top 5")
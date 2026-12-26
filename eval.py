import json
from index import search

with open("test_questions.json", encoding="utf-8") as f:
    tests = json.load(f)

hits = 0
ranks = []
for t in tests:
    results = search(t["q"], k=5)
    rank = next((r for r, (_, c) in enumerate(results, 1)
             if c["file"] == t["file"] and c["page"] == t["page"]), None)
    ranks.append(rank)
    found = rank is not None
    print("PASS" if found else "FAIL", f"(rank {rank})", "|", t["q"])
    hits += found
    if not found:
        for score, c in results[:3]:
            print("    got:", round(score, 3), c["file"], "p.", c["page"])

print(f"\n{hits}/{len(tests)} in top 5")

found_ranks = [r for r in ranks if r]
if found_ranks :
    print("average rank of correct page: ", round(sum(found_ranks)/len(found_ranks),2))
else :
    print("No correct pages found")
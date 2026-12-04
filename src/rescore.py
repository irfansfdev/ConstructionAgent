import json, pathlib, re, sys

def norm(c):
    c = c.strip().strip(".")
    return re.sub(r"^(\d+)\.(?=\d)", r"\1-", c)

def related(e, g):
    e, g = norm(e), norm(g)
    return g == e or g.startswith(e + ".") or e.startswith(g + ".")

NUM = r"\d{1,2}[-.]\d{1,3}(?:\.\d{1,3})*"

def cited_lenient(ans):
    out = set()
    for m in re.finditer(r"clauses?\s*[:#]?\s*((?:" + NUM + r"(?:\s*(?:,|and|&)\s*)?)+)", ans, flags=re.I):
        out.update(norm(t) for t in re.findall(NUM, m.group(1)))
    for block in re.findall(r"\[([^\]]*clause[^\]]*)\]", ans, flags=re.I):
        out.update(norm(t) for t in re.findall(NUM, block))
    return out

for tag in sys.argv[1:]:
    f = pathlib.Path(f"eval/runs/results_{tag}.json")
    res = json.loads(f.read_text(encoding="utf-8"))
    ans_q = [r for r in res if r["expected_clause"]]
    null_q = [r for r in res if not r["expected_clause"]]
    near = 0
    print(f"\n===== {tag} =====")
    for r in ans_q:
        c = cited_lenient(r["answer"])
        ok = any(related(r["expected_clause"], x) for x in c)
        near += ok
        if not ok:
            print(f"MISS  expected={r['expected_clause']} cited={sorted(c)} | {r['question'][:60]}")
            print("      A:", r["answer"][:200].replace("\n", " "))
    print(f"Near clause (lenient): {near}/{len(ans_q)}")
    bad = [r for r in null_q if "not found in the provided documents" not in r["answer"].lower()]
    print(f"Null OK: {len(null_q) - len(bad)}/{len(null_q)}")
    for r in bad:
        print("NULL BAD |", r["question"][:80])
        print("      A:", r["answer"][:300].replace("\n", " "))
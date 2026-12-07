import argparse, json, pathlib, re, time

from src.agent import MODEL_BUSY, ask_guarded

QUESTIONS = pathlib.Path("eval/questions.json")
NOT_FOUND = "not found in the provided documents"


def norm(c):
    # '3.2.2' -> '3-2.2' (source mein hyphen aur dot dono styles hain)
    c = c.strip().strip(".")
    return re.sub(r"^(\d+)\.(?=\d)", r"\1-", c)


def cited_clauses(answer):
    """Sirf [ ... clause X ... ] wale brackets ke andar ke clause numbers."""
    out = set()
    for block in re.findall(r"\[([^\]]*clause[^\]]*)\]", answer, flags=re.I):
        for tok in re.findall(r"\d{1,2}[-.]\d{1,3}(?:\.\d{1,3})*", block):
            out.add(norm(tok))
    return out


def related(expected, got):
    e, g = norm(expected), norm(got)
    return g == e or g.startswith(e + ".") or e.startswith(g + ".")


def ask(question, retries=4):
    for attempt in range(retries):
        text = ""
        try:
            text = ask_guarded(question)
            if text == MODEL_BUSY:
                text = ""
        except Exception as e:
            print("  exception:", str(e)[:100])
        if text:
            return text
        wait = 30 * (attempt + 1)
        print(f"  empty/failed answer (Gemini busy?), retrying in {wait}s...")
        time.sleep(wait)
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tag", default="run", help="results file ka naam, jaise recursive")
    p.add_argument("--limit", type=int, default=0, help="sirf itne sawal chalao (0 = sab)")
    p.add_argument("--delay", type=float, default=12, help="sawalon ke beech second")
    args = p.parse_args()

    items = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    out_file = pathlib.Path(f"eval/runs/results_{args.tag}.json")
    results = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else []
    done = {r["question"] for r in results}

    todo = [i for i in items if i["question"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"Already done: {len(done)} | Running now: {len(todo)}\n")

    for n, it in enumerate(todo, start=1):
        ans = ask(it["question"])
        if ans is None:
            print(f"[{n}/{len(todo)}] SKIPPED (will be retried on next run) | {it['question'][:70]}")
            continue
        low = ans.lower()
        cited = cited_clauses(ans)
        exp = it.get("expected_clause")
        rec = {
            "question": it["question"],
            "lang": it.get("lang", "en"),
            "expected_clause": exp,
            "answer": ans,
            "cited": sorted(cited),
            "said_not_found": NOT_FOUND in low,
        }
        if exp:
            rec["exact"] = norm(exp) in cited
            rec["near"] = any(related(exp, c) for c in cited)
            kws = it.get("expected_keywords", [])
            rec["keywords"] = all(k.lower() in low for k in kws) if kws else None
        else:
            rec["null_ok"] = rec["said_not_found"]
        results.append(rec)
        out_file.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

        status = ("NULL_OK" if rec["null_ok"] else "NULL_BAD") if not exp else (
            f"exact={int(rec['exact'])} near={int(rec['near'])}")
        print(f"[{n}/{len(todo)}] {status} | cited={rec['cited']} | {it['question'][:70]}")
        time.sleep(args.delay)

    # ---- summary (sab results par) ----
    ans_q = [r for r in results if r["expected_clause"]]
    null_q = [r for r in results if not r["expected_clause"]]
    print("\n===== SUMMARY =====")
    if ans_q:
        print(f"Exact clause cited : {sum(r['exact'] for r in ans_q)}/{len(ans_q)}")
        print(f"Near clause cited  : {sum(r['near'] for r in ans_q)}/{len(ans_q)}")
        wrong_nf = [r for r in ans_q if r["said_not_found"]]
        print(f"Wrongly 'Not found': {len(wrong_nf)}")
    if null_q:
        print(f"Null questions OK  : {sum(r['null_ok'] for r in null_q)}/{len(null_q)}")
    print("\n===== PROBLEMS =====")
    for r in results:
        bad = (r["expected_clause"] and not r["near"]) or (not r["expected_clause"] and not r["null_ok"])
        if bad:
            print(f"- {r['question'][:80]} | expected={r['expected_clause']} | cited={r['cited']}"
                  f" | not_found={r['said_not_found']}")


if __name__ == "__main__":
    main()
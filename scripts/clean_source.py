import pathlib, re
import ftfy   

raw = pathlib.Path("data/raw/kbtpr.txt").read_text(encoding="utf-8")
text = ftfy.fix_text(raw)                      

JUNK = [r"^\s*Sind Building Control Ordinance.*$", r"^\s*Go to Index\s*\|.*$"]
lines = [l for l in text.splitlines() if not any(re.match(p, l) for p in JUNK)]
clean = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))

out = pathlib.Path("data/processed/kbtpr_clean.txt")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(clean, encoding="utf-8")
print("Raw:", len(raw), "| Clean:", len(clean))
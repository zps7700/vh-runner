from pathlib import Path

p = Path(".github/workflows/vh-slice.yml")
s = p.read_text(encoding="utf-8", errors="ignore")
lines = s.splitlines()
out = []
for ln in lines:
    if "dispatching successor" in ln:
        out.append('          echo "=== dispatch successor first ==="')
    else:
        out.append(ln)
p.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
print("fixed:", any("dispatch successor first" in x for x in out))
print([x for x in out if "echo \"===" in x][:3])

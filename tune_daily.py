import json

p = "config.json"
c = json.load(open(p, encoding="utf-8"))
c["daily"] = {"views": 500, "plays": 150, "reviews": 3, "likes": 14}
json.dump(c, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(c["daily"])

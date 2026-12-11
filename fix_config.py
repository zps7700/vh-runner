import json, io
cfg = json.load(open('config.json', encoding='utf-8-sig'))
cfg['review']['action_mix'] = {"review": 0.55, "like": 0.35, "browse": 0.10}
cfg['review']['like_ratio'] = 0.3
with io.open('config.json', 'w', encoding='utf-8') as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
print(json.dumps(cfg['review'], ensure_ascii=False))
print(json.dumps(cfg['daily'], ensure_ascii=False))

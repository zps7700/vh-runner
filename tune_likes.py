import json, io
cfg = json.load(open('config.json', encoding='utf-8-sig'))
r = cfg['review']
r['action_mix'] = {"review": 0.30, "like": 0.45, "browse": 0.25}
r['like_ratio'] = 0.6          # 发完评论顺手点赞的概率
r['play_before_review_ratio'] = 0.55
r['min_gap_minutes'] = 15
r['max_gap_minutes'] = 70
with io.open('config.json', 'w', encoding='utf-8') as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
print(json.dumps(r, ensure_ascii=False))

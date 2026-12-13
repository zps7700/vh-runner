import json

from vh_lib import Http, load_config

cfg = load_config()
h = Http(cfg, tag="dump")
r = h.get(f"/api/works/{cfg['work_id']}/comments?page=1&limit=50")
print(r.status_code)
print(r.text[:1500])

"""Small durable state; never mark a failed or test delivery processed."""
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

def canonical_url(url):
    p=urlsplit(url)
    q=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in ("fbclid","gclid")]
    return urlunsplit((p.scheme,p.netloc,p.path.rstrip("/") or "/",urlencode(sorted(q)),""))

def load(path):
    if not path.exists():
        return {"deliveries": []}
    with path.open(encoding="utf-8") as fp:
        data=json.load(fp)
    if not isinstance(data.get("deliveries"), list):
        raise ValueError("Invalid state")
    return data

def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(path)

def record(data, item_id, day, message_id):
    data["deliveries"].append({"id":item_id,"day":day,"message_id":message_id})

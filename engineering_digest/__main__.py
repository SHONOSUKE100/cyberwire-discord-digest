"""Scheduled and manual delivery entry point."""
from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
import logging
import os
import sys
import yaml
from google import genai

from . import ai, sources, state, discord
from .examples import example, TECH_URL
from .local import LocalEditor
from .preview import build_preview

ROOT=Path(__file__).resolve().parents[1]
JST=ZoneInfo("Asia/Tokyo")

def config(name):
    return yaml.safe_load((ROOT/"configs"/name).read_text(encoding="utf-8"))

def next_topic(topics, data):
    seen={a["id"] for a in data["deliveries"]}
    return next((t for t in topics if t["id"] not in seen),None)

def prepare(kind, client, data, now):
    if kind=="learning":
        topic=next_topic(config("curriculum.yaml")["topics"],data)
        if topic is None:
            logging.info("Curriculum complete")
            return None
        url=topic["url"]
        host=urlsplit(url).hostname
        # Configured curriculum links are trusted; redirects remain on explicit hosts.
        hosts=tuple(dict.fromkeys([host, host.removeprefix("www."), "www."+host.removeprefix("www."), *topic.get("hosts",[])]))
        text=sources.read_source(url,hosts)
        post, model = ai.learning(client, topic["topic"], text, focus=topic.get("focus", ""),
                                  illustration=topic.get("illustration"))
        return topic["id"],post,"One Concept a Day",f"Week {topic['week']} · {host}",url,model
    seen={a["id"] for a in data["deliveries"]}
    articles=sources.get_articles(config("sources.yaml")["sources"],now,seen)
    if not articles:
        logging.info("No eligible recent article bodies")
        return None
    ranks=ai.rank(client,articles)
    if not ranks:
        logging.info("No article met editorial threshold")
        return None
    a=articles[ranks[0].article_id]
    post,model=ai.article(client,a.title,a.text)
    return a.url,post,"Engineering Digest",f"{a.source} · {a.published.date().isoformat()}",a.url,model

def run(kind, mode, out, provider="gemini"):
    out.mkdir(parents=True, exist_ok=True)
    if mode == "preview":
        post = example(kind)
        (out / "preview.json").write_text(post.model_dump_json(indent=2), encoding="utf-8")
        if kind == "tech":
            build_preview(out, post, "Engineering Digest", "Databricks · 2026-12-18", TECH_URL)
        else:
            build_preview(out, post, "One Concept a Day", "Week 1 · MDN", config("curriculum.yaml")["topics"][0]["url"])
        return 0
    now=datetime.now(JST)
    today=now.date().isoformat()
    path=ROOT/"state"/f"{kind}.json"
    data=state.load(path)
    if mode=="send" and (kind=="learning" and now.weekday()>=5 or any(a["day"]==today for a in data["deliveries"])):
        logging.info("Already posted today or weekend; skipping")
        return 0
    env_key="DISCORD_LEARNING_WEBHOOK_URL" if kind=="learning" else "DISCORD_TECH_WEBHOOK_URL"
    webhook=os.getenv(env_key,"")
    if mode in ("send","test") and not webhook:
        if mode=="send":
            logging.warning("%s is not configured; skipping without changing state",env_key)
            return 0
        raise RuntimeError(f"Configure {env_key} first")
    if webhook and not discord.valid_webhook(webhook):
        raise RuntimeError(f"Configure a valid Discord webhook in {env_key}")
    if provider == "gemini":
        key = os.getenv("GEMINI_API_KEY", "")
        if not key:
            raise RuntimeError("GEMINI_API_KEY not configured")
        client = genai.Client(api_key=key)
    else:
        client = LocalEditor(provider)
    result=prepare(kind,client,data,now)
    if result is None:
        return 0
    item_id,post,category,label,url,model=result
    label+=f" | {model}"
    image = build_preview(out, post, category, label, url, test=mode=="test")
    if mode=="dry-run":
        logging.info("Generated preview without sending or updating state")
        return 0
    message_id=discord.deliver(webhook,post,category,label,url,test=mode=="test",image=image)
    if mode=="send":
        state.record(data,item_id,today,message_id)
        state.save(path,data)
    logging.info("Delivery confirmed")
    return 0

def main():
    parser=ArgumentParser()
    parser.add_argument("kind",choices=["learning","tech"])
    parser.add_argument("--mode",choices=["send","test","dry-run","preview"],default="dry-run")
    parser.add_argument("--output",type=Path,default=ROOT/"out")
    parser.add_argument("--provider", choices=["gemini", "claude", "codex"], default="gemini")
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    try:
        return run(args.kind,args.mode,args.output,args.provider)
    except Exception as exc:
        # Do not log exception text from third-party HTTP clients; may include secret URLs.
        logging.error("Digest failed (%s): check configuration, source availability and delivery status",type(exc).__name__)
        if isinstance(exc,RuntimeError) and str(exc).startswith(("Configure ","GEMINI_API_KEY","Discord ")):
            logging.error("%s",exc)
        return 1

if __name__=="__main__":
    sys.exit(main())

"""Single confirmed webhook delivery. Use V2 for text and stable embeds for images."""
import json
import logging
import time
import requests
from urllib.parse import urlsplit
from .models import Editorial

def payload_for(post: Editorial, category: str, source_label: str, url: str, test=False, image=None, v2=True):
    category=("🧪 TEST | " if test else "")+category
    sections=[("概要",post.overview),("ポイント","\n".join("• "+p for p in post.points)),("実務との接点",post.practical)]
    if post.question:
        sections.append(("今日の問い",post.question))
    body="\n\n".join("**"+k+"**\n"+v for k,v in sections)
    source=f"{source_label}\n<{url}>"
    root={"username":category[:80],"allowed_mentions":{"parse":[]}}
    if v2 and image is None:
        components=[{"type":10,"content":"## "+post.title},{"type":10,"content":body},{"type":24,"items":[{"label":"詳しい解説","expanded":False,"components":[{"type":10,"content":post.detail}]}]},{"type":10,"content":source}]
        return {**root,"flags":32768,"components":[{"type":17,"accent_color":0x175D89,"components":components}]}
    embed={"title":post.title,"url":url,"description":body+"\n\n**詳細**\n"+post.detail,"color":0x175D89,"footer":{"text":source_label[:180]}}
    if image is not None:
        embed["image"]={"url":"attachment://diagram.png"}
        root["attachments"]=[{"id":0,"filename":"diagram.png","description":post.diagram.caption if post.diagram else "技術概念の図"}]
    return {**root,"embeds":[embed]}

def valid_webhook(url):
    try:
        p=urlsplit(url)
        return p.scheme=="https" and p.hostname in ("discord.com","discordapp.com","canary.discord.com","ptb.discord.com") and p.port in (None,443) and not p.username and not p.password and p.path.startswith("/api/webhooks/")
    except ValueError:
        return False

def send(webhook, payload, image=None):
    params={"wait":"true"}
    if "components" in payload:
        params["with_components"]="true"
    for attempt in range(3):
        try:
            if image is None:
                response=requests.post(webhook,params=params,json=payload,timeout=25)
            else:
                response=requests.post(webhook,params=params,data={"payload_json":json.dumps(payload,ensure_ascii=False)},files={"files[0]":("diagram.png",image,"image/png")},timeout=25)
        except requests.RequestException:
            # The result might have been committed. Never include secret URL or retry an ambiguous POST.
            raise RuntimeError("Discord request outcome unknown; check channel before retrying") from None
        if response.status_code==429 and attempt<2:
            try:
                delay=float(response.json().get("retry_after",1))
            except (ValueError,TypeError):
                delay=1
            time.sleep(min(max(delay,1),30))
            continue
        return response
    raise AssertionError("unreachable")

def deliver(webhook,post,category,source_label,url,test=False,image=None):
    payload=payload_for(post,category,source_label,url,test,image)
    response=send(webhook,payload,image)
    if response.status_code==400 and "components" in payload:
        logging.warning("V2 format rejected; falling back to legacy embed")
        response=send(webhook,payload_for(post,category,source_label,url,test,image,v2=False),image)
    return confirmed_id(response)

def confirmed_id(response):
    if response.status_code >= 400:
        raise RuntimeError(f"Discord rejected delivery (HTTP {response.status_code})")
    try:
        mid=str(response.json()["id"])
        if not mid.isdigit():
            raise ValueError("invalid message ID")
    except (ValueError,KeyError,TypeError):
        raise RuntimeError("Discord did not confirm message ID; check channel") from None
    return mid

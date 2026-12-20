"""Send one short post. Upgrade that same message to a collapsible layout when possible."""
import json
import logging
import time
from urllib.parse import urlsplit

import requests

from .models import Editorial

COLORS = {"Engineering Digest": 0x006E62, "Security Digest": 0xB44220}
NO_MENTIONS = {"parse": []}


def media_name(image):
    if image.startswith((b"GIF89a", b"GIF87a")):
        return "slides.gif", "image/gif"
    return "diagram.png", "image/png"


def alternative(post):
    diagram = post.diagram
    if not diagram:
        return "\n".join([post.title, *post.points])
    items = [diagram.title, diagram.caption]
    for i, label in enumerate(diagram.labels):
        items.append(label + ("　" + diagram.notes[i] if diagram.notes else ""))
    return "\n".join(items)


def collapsed_body(post, source_label):
    groups = [post.overview, "\n".join("• " + p for p in post.points),
              "**実務で使うなら**\n" + post.practical, post.detail]
    if post.question:
        groups.append("**今日の問い**\n" + post.question)
    groups.append("-# " + source_label[:220])
    return "\n\n".join(groups)


def components_for(post, category, source_label, url, filename=None):
    parts = []
    if filename:
        media = {"media": {"url": "attachment://" + filename}, "description": alternative(post)}
        parts.append({"type": 12, "items": [media]})
    else:
        parts.append({"type": 10, "content": f"### {post.title}\n{post.overview}"})
    details = collapsed_body(post, source_label)
    if not filename:
        details = details.removeprefix(post.overview).lstrip()
    parts.append({"type": 24, "items": [{
        "label": "解説と今日の問い" if post.question else "もう少し詳しく",
        "expanded": False,
        "components": [{"type": 10, "content": details}],
    }]})
    credit = source_label.split(" | ")[0][:70]
    parts.append({"type": 10, "content": f"-# {credit}  ·  [出典を開く](<{url}>)"})
    return {"flags": 32768, "allowed_mentions": NO_MENTIONS,
            "components": [{"type": 17, "accent_color": COLORS.get(category, 0x1057CF), "components": parts}]}


def payload_for(post: Editorial, category: str, source_label: str, url: str, test=False, image=None, v2=True):
    root = {"username": (("🧪 TEST | " if test else "") + category)[:80], "allowed_mentions": NO_MENTIONS}
    if v2 and not image:
        return {**root, **components_for(post, category, source_label, url)}
    # Discord's execute-webhook API disallows files[n] with IS_COMPONENTS_V2.
    # This poster is the final, readable fallback even if the optional edit fails.
    embed = {"title": post.title, "url": url, "color": COLORS.get(category, 0x1057CF),
             "footer": {"text": source_label.split(" | ")[0][:70]}}
    if image:
        name, _ = media_name(image)
        embed["image"] = {"url": "attachment://" + name}
        root["attachments"] = [{"id": 0, "filename": name, "description": alternative(post)}]
    else:
        embed["description"] = post.overview + "\n\n" + post.practical
    return {**root, "embeds": [embed]}


def valid_webhook(url):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname in ("discord.com", "discordapp.com", "canary.discord.com", "ptb.discord.com")
                and p.port in (None, 443) and not p.username and not p.password and p.path.startswith("/api/webhooks/"))
    except ValueError:
        return False


def send(webhook, payload, image=None):
    params = {"wait": "true"}
    if "components" in payload:
        params["with_components"] = "true"
    for attempt in range(3):
        try:
            if not image:
                response = requests.post(webhook, params=params, json=payload, timeout=25)
            else:
                name, mime = media_name(image)
                response = requests.post(
                    webhook, params=params, data={"payload_json": json.dumps(payload, ensure_ascii=False)},
                    files={"files[0]": (name, image, mime)}, timeout=25,
                )
        except requests.RequestException:
            raise RuntimeError("Discord request outcome unknown; check channel before retrying") from None
        if response.status_code == 429 and attempt < 2:
            try:
                delay = float(response.json().get("retry_after", 1))
            except (ValueError, TypeError, AttributeError):
                delay = 1
            time.sleep(min(max(delay, 1), 30))
            continue
        return response


def add_fold(webhook, message_id, response, post, category, source_label, url, image):
    # Keep the attachment by its Discord snowflake, never the multipart index.
    # A failed/ambiguous PATCH must never cause another POST or block state updates.
    filename, _ = media_name(image)
    uploaded = response.json().get("attachments") or []
    attachment_id = next((str(a.get("id")) for a in uploaded if a.get("filename") == filename), "")
    if not attachment_id.isdigit():
        logging.info("Attachment ID unavailable, keeping the short embed")
        return
    payload = components_for(post, category, source_label, url, filename)
    payload.update(content=None, embeds=[], attachments=[
        {"id": attachment_id, "filename": filename, "description": alternative(post)}
    ])
    endpoint = urlsplit(webhook)
    edit_url = endpoint._replace(path=endpoint.path.rstrip("/") + "/messages/" + message_id).geturl()
    try:
        resp = requests.patch(edit_url, params={"with_components": "true"}, json=payload, timeout=12)
        if resp.status_code >= 400:
            logging.warning("Optional details unavailable (HTTP %s), keeping the short embed", resp.status_code)
    except requests.RequestException:
        logging.warning("Optional edit unconfirmed, original message already delivered")


def deliver(webhook, post, category, source_label, url, test=False, image=None):
    payload = payload_for(post, category, source_label, url, test, image)
    response = send(webhook, payload, image)
    if image and response.status_code in (400, 413):
        logging.warning("Attachment rejected, switching to a short text card")
        image = None
        payload = payload_for(post, category, source_label, url, test)
        response = send(webhook, payload)
    if response.status_code == 400 and "components" in payload:
        response = send(webhook, payload_for(post, category, source_label, url, test, v2=False))
    message_id = confirmed_id(response)
    if image:
        add_fold(webhook, message_id, response, post, category, source_label, url, image)
    return message_id


def confirmed_id(response):
    if response.status_code >= 400:
        raise RuntimeError(f"Discord rejected delivery (HTTP {response.status_code})")
    try:
        mid = str(response.json()["id"])
        if not mid.isdigit():
            raise ValueError("invalid message ID")
    except (ValueError, KeyError, TypeError):
        raise RuntimeError("Discord did not confirm message ID; check channel") from None
    return mid

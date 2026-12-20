"""Write the exact files and body used for delivery, without storing a webhook URL."""
import json

from . import discord
from .render import illustration, render


def build_preview(out, post, category, label, url, test=False):
    image = illustration(post, category)
    name = discord.media_name(image)[0] if image else None
    for stale in ("slides.gif", "diagram.png", "discord-components.json"):
        (out / stale).unlink(missing_ok=True)
    if name:
        (out / name).write_bytes(image)
    if name == "slides.gif":
        (out / "diagram.png").write_bytes(render(post.diagram, category))
    payload = discord.payload_for(post, category, label, url, test=test, image=image)
    (out / "post.json").write_text(post.model_dump_json(indent=2), encoding="utf-8")
    (out / "discord-payload.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if name:
        folded = discord.components_for(post, category, label, url, name)
        (out / "discord-components.json").write_text(json.dumps(folded, ensure_ascii=False, indent=2), encoding="utf-8")
    return image

"""Regression tests, with no live services, credentials or CLI invocations."""
import io
import json
import os
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from google.genai import errors
from PIL import Image, ImageDraw
import requests

from engineering_digest import ai, discord, generation, render
from engineering_digest.__main__ import run
from engineering_digest.examples import example
from engineering_digest.local import LocalEditor, strict_schema
from engineering_digest.models import Diagram, Editorial
from podcast_digest import Episode, PODCASTS, summarize_episode, post_to_discord

URL = "https://example.org/story"
WEBHOOK = "https://discord.com/api/webhooks/123/fake"
GIF = b"GIF89a"
CATEGORY = "One Concept a Day"


def ok():
    return Mock(status_code=200, json=Mock(return_value={
        "id": "333", "attachments": [{"id": "555", "filename": "slides.gif"}],
    }))


class VisualTests(unittest.TestCase):
    def test_process_poster_and_animation(self):
        post = example()
        with Image.open(io.BytesIO(render.slideshow(post.diagram, CATEGORY))) as image:
            self.assertEqual(image.format, "GIF")
            self.assertEqual(image.size, (960, 780))
            self.assertEqual(image.info["loop"], 0)
            holds = []
            for frame in range(image.n_frames):
                image.seek(frame)
                if image.info["duration"] >= 3500:
                    holds.append(frame)
                image.load()
            self.assertEqual(len(holds), 4)
            self.assertEqual(holds[0], 0)
            self.assertGreater(image.n_frames, len(holds))

    def test_no_motion_between_unordered_nodes(self):
        for kind, n in (("comparison", 2), ("architecture", 4)):
            diagram = Diagram(kind=kind, title="構成の違い", labels=["DB", "API", "Web", "認証"][:n],
                              icons=["database", "code", "globe", "key"][:n],
                              notes=["保存", "取得", "表示", "確認"][:n], caption="それぞれの役割")
            with Image.open(io.BytesIO(render.slideshow(diagram, CATEGORY))) as image:
                self.assertEqual(image.n_frames, n+1)

    def test_no_diagram_or_font(self):
        post = example()
        post.diagram = None
        self.assertTrue(render.illustration(post, CATEGORY).startswith(b"\x89PNG"))
        with patch("engineering_digest.render.font", side_effect=OSError):
            self.assertIsNone(render.illustration(example(), CATEGORY))

    def test_no_dangling_bracket(self):
        draw = ImageDraw.Draw(Image.new("RGB", (100,100)))
        title = "MACアドレス（指紋型）"
        f = render.font(36)
        lines = render.wrap(draw, title, f, draw.textlength(title[:-1], font=f)+1)
        self.assertEqual("".join(lines), title)
        self.assertFalse(any(line.startswith("）") or line.endswith("（") for line in lines))

    def test_one_post_then_same_message_edit(self):
        post = example()
        with patch("engineering_digest.discord.requests.post", return_value=ok()) as create, \
             patch("engineering_digest.discord.requests.patch", return_value=ok()) as edit:
            self.assertEqual(discord.deliver(WEBHOOK, post, CATEGORY, "Week 1 | Hydrogen", URL, True, GIF), "333")
        create.assert_called_once()
        kw = create.call_args.kwargs
        self.assertEqual(kw["files"]["files[0]"], ("slides.gif", GIF, "image/gif"))
        self.assertEqual(kw["params"], {"wait": "true"})
        first = json.loads(kw["data"]["payload_json"])
        self.assertIn("TEST", first["username"])
        self.assertNotIn("description", first["embeds"][0])
        self.assertNotIn("components", first)
        self.assertEqual(first["embeds"][0]["image"]["url"], "attachment://slides.gif")
        edit.assert_called_once()
        self.assertEqual(edit.call_args.args[0], WEBHOOK + "/messages/333")
        body = edit.call_args.kwargs["json"]
        self.assertEqual(body["flags"], 32768)
        self.assertEqual(body["embeds"], [])
        self.assertEqual(body["attachments"][0]["id"], "555")
        self.assertEqual(body["allowed_mentions"], {"parse": []})
        media, fold, source = body["components"][0]["components"]
        self.assertEqual(media["type"], 12)
        self.assertIn(post.diagram.notes[0], media["items"][0]["description"])
        self.assertFalse(fold["items"][0]["expanded"])
        self.assertIn(post.detail, fold["items"][0]["components"][0]["content"])
        self.assertIn(URL, source["content"])

    def test_edit_failure_is_never_a_second_post(self):
        for effect in (requests.Timeout(WEBHOOK), Mock(status_code=400), Mock(status_code=503)):
            with patch("engineering_digest.discord.send", return_value=ok()) as send, \
                 patch("engineering_digest.discord.requests.patch", side_effect=[effect]):
                self.assertEqual(discord.deliver(WEBHOOK, example(), CATEGORY, "MDN", URL, image=GIF), "333")
                send.assert_called_once()

    def test_no_id_no_edit(self):
        for status in (200, 500):
            res = Mock(status_code=status, json=Mock(return_value={}))
            with patch("engineering_digest.discord.send", return_value=res) as send, \
                 patch("engineering_digest.discord.requests.patch") as edit:
                with self.assertRaises(RuntimeError):
                    discord.deliver(WEBHOOK, example(), CATEGORY, "MDN", URL, image=GIF)
                send.assert_called_once()
                edit.assert_not_called()

    def test_bad_attachment_compact_fallback(self):
        post = example()
        responses = [Mock(status_code=413), Mock(status_code=400), ok()]
        with patch("engineering_digest.discord.send", side_effect=responses) as send:
            self.assertEqual(discord.deliver(WEBHOOK, post, CATEGORY, "MDN", URL, image=GIF), "333")
        self.assertEqual(send.call_count, 3)
        self.assertIn("components", send.call_args_list[1].args[1])
        last = send.call_args_list[2].args[1]
        self.assertNotIn(post.detail, last["embeds"][0]["description"])
        self.assertNotIn("attachments", last)


class EditorTests(unittest.TestCase):
    @patch("engineering_digest.generation.time.sleep")
    def test_defaults_and_failover(self, sleep):
        for code in (404, 429, 503):
            client = Mock()
            exception = errors.APIError(code, {"error": {"code": code, "message": "offline"}})
            client.models.generate_content.side_effect = [exception] * (2 if code == 503 else 1) + [SimpleNamespace(text="ok")]
            with patch.dict(os.environ, {"GEMINI_MODELS": "", "GEMINI_MODEL": ""}):
                self.assertEqual(generation.generate_with_model_fallback(client, "prompt"), ("ok", "gemini-3.8-flash"))
            self.assertEqual([c.kwargs["model"] for c in client.models.generate_content.call_args_list],
                             ["gemini-4-hydrogen"] * (2 if code == 503 else 1) + ["gemini-3.8-flash"])
        sleep.assert_called_once_with(5)

    @patch("engineering_digest.generation.time.sleep")
    def test_hydrogen_recovers(self, sleep):
        client = Mock()
        client.models.generate_content.side_effect = [
            errors.APIError(503, {"error": {"code": 503}}), SimpleNamespace(text="recovered")
        ]
        with patch.dict(os.environ, {"GEMINI_MODELS": "", "GEMINI_MODEL": ""}):
            self.assertEqual(generation.generate_with_model_fallback(client, "prompt"), ("recovered", generation.HYDROGEN))
        sleep.assert_called_once_with(5)

    def test_credentials_error_stops(self):
        client = Mock()
        client.models.generate_content.side_effect = errors.APIError(403, {"error":{"code":403}})
        with self.assertRaises(errors.APIError):
            generation.generate_with_model_fallback(client, "prompt")
        client.models.generate_content.assert_called_once()

    def test_bad_optional_diagram_keeps_text(self):
        raw = example().model_dump()
        raw["diagram"]["labels"] = ["incomplete"]
        with patch("engineering_digest.ai.generate_with_model_fallback", return_value=(json.dumps(raw), "model")):
            post, _ = ai.learning(None, "topic", "source")
        self.assertIsNone(post.diagram)
        self.assertEqual(post.overview, example().overview)

    def test_provider_dry_runs_are_isolated(self):
        output = SimpleNamespace(stdout=example().model_dump_json())
        for provider in ("claude", "codex"):
            with TemporaryDirectory() as tmp, patch.dict(os.environ, {"GEMINI_API_KEY": "private",
                    "DISCORD_LEARNING_WEBHOOK_URL": WEBHOOK}), \
                 patch("engineering_digest.local.subprocess.run", return_value=output) as cli, \
                 patch("engineering_digest.sources.read_source", return_value="SOURCE\n$(example)"), \
                 patch("engineering_digest.__main__.genai.Client") as client, \
                 patch("engineering_digest.discord.deliver") as send, \
                 patch("engineering_digest.state.load", return_value={"deliveries": []}), \
                 patch("engineering_digest.state.save") as save:
                self.assertEqual(run("learning", "dry-run", Path(tmp), provider), 0)
                self.assertTrue((Path(tmp) / "slides.gif").is_file())
                client.assert_not_called()
                send.assert_not_called()
                save.assert_not_called()
                argv, kwargs = cli.call_args.args[0], cli.call_args.kwargs
                self.assertEqual(argv[0], provider)
                self.assertNotIn("$(example)", str(argv))
                self.assertIn("SOURCE", kwargs["input"])
                self.assertNotIn("GEMINI_API_KEY", kwargs["env"])
                self.assertNotIn("DISCORD_LEARNING_WEBHOOK_URL", kwargs["env"])
                self.assertFalse(kwargs.get("shell"))
                self.assertFalse(Path(kwargs["cwd"]).exists())
                self.assertIn("--tools" if provider == "claude" else "read-only", argv)

    def test_reviewed_diagram_does_not_replace_the_generated_text(self):
        reviewed = example().diagram
        generated = example("tech")
        with patch("engineering_digest.ai.structured", return_value=(generated, "model")) as llm:
            post, model = ai.learning(None, "IP", "body", focus="宛先", illustration=reviewed.model_dump())
        self.assertIn("宛先", llm.call_args.args[1])
        self.assertEqual(post.diagram, reviewed)
        self.assertEqual(post.overview, example("tech").overview)
        self.assertEqual(model, "model")

    def test_schema_for_local_editor(self):
        schema = strict_schema(Editorial)
        self.assertEqual(set(schema["required"]), set(schema["properties"]))
        self.assertFalse(schema["$defs"]["Diagram"]["additionalProperties"])
        with self.assertRaises(ValueError):
            LocalEditor("bash")

    def test_security_uses_same_illustrated_layout(self):
        episode = Episode(PODCASTS[0], 2777, "story", "2026-12-18", URL, None, "notes "*40, "id")
        with patch("podcast_digest.fetch_transcript", return_value=None), \
             patch("podcast_digest.generate_audio_summary") as audio, \
             patch("engineering_digest.local.LocalEditor.generate", return_value=(example().model_dump_json(), "codex")):
            post, source, model = summarize_episode(LocalEditor("codex"), episode)
            self.assertEqual(source, "公式Show Notes")
            audio.assert_not_called()
        with patch("engineering_digest.discord.deliver") as deliver:
            post_to_discord(WEBHOOK, episode, post, source, model, test_mode=True)
            self.assertTrue(deliver.call_args.kwargs["image"].startswith(b"GIF"))
            self.assertTrue(deliver.call_args.kwargs["test"])
            self.assertIn("公式Show Notes", deliver.call_args.args[3])

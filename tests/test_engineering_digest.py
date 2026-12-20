import io
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from PIL import Image
from pydantic import ValidationError

from engineering_digest import ai, discord, sources, state
from engineering_digest.__main__ import config, next_topic, example, run
from engineering_digest.models import Diagram, Editorial, Ranking, RankedArticle
from engineering_digest.render import render
from podcast_digest import Episode, PODCASTS, post_to_discord

class EngineeringTests(unittest.TestCase):
    def test_curriculum_is_60_ordered_unique_topics(self):
        topics=config("curriculum.yaml")["topics"]
        self.assertEqual(len(topics),60)
        self.assertEqual(len({t["id"] for t in topics}),60)
        self.assertEqual([t["week"] for t in topics], [i for i in range(1,13) for _ in range(5)])
        self.assertEqual(next_topic(topics, {"deliveries":[{"id":topics[0]["id"]}]})["id"],topics[1]["id"])

    def test_sources_ten_and_https(self):
        feeds=config("sources.yaml")["sources"]
        self.assertEqual(len(feeds),10)
        self.assertTrue(all(f["feed"].startswith("https://") and f["article_hosts"] for f in feeds))

    def test_diagram_constraints(self):
        with self.assertRaises(ValidationError):
            Diagram(kind="comparison",title="X",labels=["Only one","Two","Three"],caption="x")
        with self.assertRaises(ValidationError):
            Editorial(title="x",overview="x",points=["a"],practical="x",detail="x")

    def test_all_diagram_layouts_render(self):
        data=[("process",["要求","処理","結果"]),("comparison",["先読み","遅延読み込み"]),("architecture",["サーバー","キャッシュ","DB","キュー"])]
        for kind,labels in data:
            img=render(Diagram(kind=kind,title="日本語の構成図",labels=labels,caption="仕組みを簡略化した図です。"))
            with Image.open(io.BytesIO(img)) as im:
                self.assertEqual(im.format,"PNG")
                self.assertEqual(im.width,960)
                im.verify()

    def test_webhook_payload_legacy_image_and_v2_without_image(self):
        post=example()
        plain=discord.payload_for(post,"Learning","Source","https://example.org")
        self.assertEqual(plain["flags"],32768)
        self.assertNotIn("embeds",plain)
        img=discord.payload_for(post,"Learning","Source","https://example.org",image=b"png")
        self.assertEqual(img["embeds"][0]["image"]["url"],"attachment://diagram.png")
        self.assertNotIn("flags",img)
        self.assertEqual(img["allowed_mentions"],{"parse":[]})

    def test_confirmed_send_and_v2_400_fallback(self):
        bad=Mock(status_code=400)
        good=Mock(status_code=200); good.json.return_value={"id":"1234"}
        with patch("engineering_digest.discord.send",side_effect=[bad,good]) as send:
            mid=discord.deliver("secret",example(),"Learning","Source","https://example.org")
            self.assertEqual(mid,"1234")
            self.assertIn("components",send.call_args_list[0].args[1])
            self.assertIn("embeds",send.call_args_list[1].args[1])

    def test_no_retry_on_ambiguous_http_failure(self):
        with patch("engineering_digest.discord.send",return_value=Mock(status_code=503)) as send:
            with self.assertRaises(RuntimeError):
                discord.deliver("secret",example(),"Tech","Source","https://example.org")
            send.assert_called_once()

    def test_webhook_host_validation(self):
        self.assertTrue(discord.valid_webhook("https://discord.com/api/webhooks/123/token"))
        self.assertFalse(discord.valid_webhook("https://discord.com.attacker.org/api/webhooks/123/token"))

    def test_rank_ids_validation_and_threshold(self):
        candidate= sources.Candidate("a","a","https://example.org",datetime.now(timezone.utc),("example.org",),"body")
        def r(i,score,eligible=True):
            return RankedArticle(article_id=i,transferable=30,tradeoffs=score,learning=20,novelty=10,reliability=10,eligible=eligible)
        with patch("engineering_digest.ai.structured",return_value=(Ranking(articles=[r(0,10),r(1,20,False)]),"m")):
            self.assertEqual([a.article_id for a in ai.rank(None,[candidate,candidate])],[0])
        with patch("engineering_digest.ai.structured",return_value=(Ranking(articles=[r(1,10)]),"m")):
            with self.assertRaises(RuntimeError):
                ai.rank(None,[candidate])

    def test_safe_redirect_and_dedup(self):
        self.assertFalse(sources.allowed("https://example.org@evil.org/x",("example.org",)))
        self.assertFalse(sources.allowed("http://example.org/x",("example.org",)))
        self.assertEqual(state.canonical_url("https://example.org/a/?utm_source=a&x=1#more"),"https://example.org/a?x=1")
        self.assertTrue(sources.allowed("https://example.org/x",("example.org",)))

    def test_rss_filters_old_untrusted_and_seen(self):
        xml="""<rss version="2.0"><channel><title>x</title>
        <item><title>Good</title><link>https://example.org/good?utm_source=x</link><pubDate>Fri, 18 Dec 2026 00:00:00 GMT</pubDate></item>
        <item><title>Old</title><link>https://example.org/old</link><pubDate>Fri, 01 May 2026 00:00:00 GMT</pubDate></item>
        <item><title>Bad host</title><link>https://elsewhere.org/bad</link><pubDate>Fri, 18 Dec 2026 00:00:00 GMT</pubDate></item>
        <item><title>Seen</title><link>https://example.org/seen</link><pubDate>Fri, 18 Dec 2026 00:00:00 GMT</pubDate></item></channel></rss>"""
        with patch("engineering_digest.sources.fetch",return_value=xml.encode()):
            items=sources.fetch_candidates({"name":"x","feed":"https://example.org/feed","article_hosts":["example.org"]},datetime(2026,12,20,tzinfo=timezone.utc),{"https://example.org/seen"})
        self.assertEqual([item.url for item in items],["https://example.org/good"])

    def test_state_roundtrip(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"state.json"
            data=state.load(path)
            state.record(data,"w01-1","2026-12-21","1234")
            state.save(path,data)
            self.assertEqual(state.load(path),data)

    def test_preview_no_network_or_state(self):
        with TemporaryDirectory() as temp, patch("engineering_digest.__main__.genai.Client") as client:
            self.assertEqual(run("learning","preview",Path(temp)),0)
            client.assert_not_called()
            self.assertTrue((Path(temp)/"diagram.png").is_file())

    def test_dry_run_and_test_mode_never_persist(self):
        with TemporaryDirectory() as temp, patch.dict("os.environ",{"GEMINI_API_KEY":"fake","DISCORD_LEARNING_WEBHOOK_URL":"https://discord.com/api/webhooks/123/fake"}), patch("engineering_digest.__main__.genai.Client"), patch("engineering_digest.__main__.prepare",return_value=("id",example(),"Learning","Source","https://example.org","model")), patch("engineering_digest.state.load",return_value={"deliveries":[]}), patch("engineering_digest.state.save") as save, patch("engineering_digest.discord.deliver",return_value="123") as deliver:
            self.assertEqual(run("learning","dry-run",Path(temp)),0)
            deliver.assert_not_called()
            self.assertEqual(run("learning","test",Path(temp)),0)
            deliver.assert_called_once()
            self.assertTrue(deliver.call_args.kwargs["test"])
            save.assert_not_called()

    def test_security_v2_keeps_detail(self):
        ep=Episode(PODCASTS[0],2730,"Title","2026-12-19","https://thecyberwire.com/example",None,"","ep")
        summary="## 3文で概要\n- A\n- B\n- C\n\n## 主要トピック\nTopic\n\n## 実生活・開発で意識すること\nMitigation"
        good=Mock(status_code=200); good.json.return_value={"id":"4321"}
        with patch("engineering_digest.discord.send",return_value=good) as send:
            post_to_discord("secret",ep,summary,"official","model",components_v2=True)
        payload=send.call_args.args[1]
        self.assertEqual(payload["flags"],32768)
        self.assertIn("Mitigation",json.dumps(payload,ensure_ascii=False))
        self.assertIn("Topic",json.dumps(payload,ensure_ascii=False))

    def test_security_diagram_json_is_removed_and_validated(self):
        from podcast_digest import extract_security_diagram
        raw="## 3文で概要\n要点\n\n## 図解\n"+example().diagram.model_dump_json()
        text,diagram=extract_security_diagram(raw)
        self.assertNotIn("図解",text)
        self.assertEqual(diagram.kind,"process")
        text,diagram=extract_security_diagram("要点\n## 図解\ninvalid")
        self.assertEqual(text,"要点")
        self.assertIsNone(diagram)

    def test_structured_output_roundtrip(self):
        with patch("engineering_digest.ai.generate_with_model_fallback",return_value=(example().model_dump_json(),"m")) as generate:
            post,model=ai.structured(None,"prompt",Editorial)
        self.assertEqual(model,"m")
        self.assertEqual(post.title,example().title)
        self.assertIsNotNone(generate.call_args.kwargs["config"])

if __name__ == "__main__":
    unittest.main()

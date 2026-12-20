"""Bounded, allow-listed fetching of official article bodies and RSS indexes."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit, urljoin
import logging
import feedparser
import requests
from bs4 import BeautifulSoup
from .state import canonical_url

HTTP = requests.Session()
HTTP.headers["User-Agent"] = "engineering-digest/1.0 (educational article summaries)"
MAX_BYTES = 3_000_000

@dataclass(frozen=True)
class Candidate:
    source: str
    title: str
    url: str
    published: datetime
    hosts: tuple[str, ...]
    text: str = ""

def allowed(url, hosts):
    try:
        p = urlsplit(url)
        return p.scheme == "https" and p.hostname in hosts and not (p.username or p.password) and p.port in (None,443)
    except ValueError:
        return False

def fetch(url, hosts):
    for _ in range(5):
        if not allowed(url, hosts):
            raise ValueError("URL outside configured HTTPS host allowlist")
        with HTTP.get(url, timeout=(8,18), stream=True, allow_redirects=False) as r:
            if 300 <= r.status_code < 400:
                url = urljoin(url, r.headers.get("Location", ""))
                continue
            r.raise_for_status()
            data = bytearray()
            for chunk in r.iter_content(65536):
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise ValueError("Response exceeds byte limit")
            return bytes(data)
    raise ValueError("Too many redirects")

def extract_text(raw):
    soup = BeautifulSoup(raw,"html.parser")
    for node in soup(["script","style","nav","footer","header","aside","form","noscript"]):
        node.decompose()
    root = soup.select_one("article") or soup.select_one("main") or soup.body or soup
    return " ".join(root.stripped_strings)[:24000]

def read_source(url, hosts):
    text = extract_text(fetch(url, hosts))
    if len(text) < 400:
        raise ValueError("Source body too short")
    return text

def fetch_candidates(source, now, seen):
    feed_hosts = tuple(source.get("feed_hosts", [urlsplit(source["feed"]).hostname]))
    article_hosts = tuple(source["article_hosts"])
    feed = feedparser.parse(fetch(source["feed"], feed_hosts))
    if not feed.version or (not feed.entries and feed.bozo):
        raise ValueError("Feed could not be parsed")
    candidates=[]
    for e in feed.entries:
        url = e.get("link","")
        date = e.get("published_parsed") or e.get("updated_parsed")
        if not date or not allowed(url,article_hosts):
            continue
        url = canonical_url(url)
        published = datetime(*date[:6], tzinfo=timezone.utc)
        if not now-timedelta(days=7) <= published <= now or url in seen:
            continue
        title = BeautifulSoup(e.get("title",""),"html.parser").get_text(" ",strip=True)
        if not title:
            continue
        candidates.append(Candidate(source["name"],title[:240],url,published,article_hosts))
    # Only verify actual article bodies; an RSS excerpt isn't treated as the article.
    return sorted(candidates,key=lambda a:a.published, reverse=True)[:3]

def get_articles(sources, now, seen, maximum=8):
    pools=[]
    feed_ok=0
    for source in sources:
        try:
            pools.append(fetch_candidates(source,now,seen))
            feed_ok+=1
        except Exception as exc:
            logging.warning("Feed %s unavailable (%s)",source["name"],type(exc).__name__)
    if not feed_ok:
        raise RuntimeError("All configured feeds unavailable")
    # Round-robin prevents one high-volume feed dominating the source pool.
    selected=[]; visited=set(seen); attempted=0
    for i in range(3):
        for pool in pools:
            if i >= len(pool):
                continue
            a=pool[i]
            if a.url in visited:
                continue
            visited.add(a.url)
            attempted+=1
            try:
                text=read_source(a.url,a.hosts)
                selected.append(Candidate(a.source,a.title,a.url,a.published,a.hosts,text))
            except Exception as exc:
                logging.warning("Article body unavailable from %s (%s)",a.source,type(exc).__name__)
            if len(selected) >= maximum or attempted >= maximum*2:
                return selected
    return selected

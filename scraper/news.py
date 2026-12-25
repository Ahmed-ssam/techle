"""Collect electronics news and reviews from RSS feeds into data/articles.json.

    python -m scraper.news

Only the headline, a short excerpt, the link and the address of the picture in
the feed are kept. The article and the picture stay on the site that made them.
"""

import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import feedparser
from bs4 import BeautifulSoup

from advisor.categories import GROUPS, groups_in
from advisor.data import DATA_DIR, Article, read_json, write_json
from scraper.web import Fetcher

FEEDS = {
    "GSMArena": ("https://www.gsmarena.com/rss-news-reviews.php3",),
    "Notebookcheck": (
        "https://www.notebookcheck.net/News.152.100.html",
        "https://www.notebookcheck.net/RSS-Feed-Notebook-Reviews.8156.0.html",
    ),
    "The Verge": ("https://www.theverge.com/rss/index.xml",),
    "Engadget": ("https://www.engadget.com/rss.xml",),
    "Ars Technica": ("https://arstechnica.com/gadgets/feed/",),
    "TechRadar": (
        "https://www.techradar.com/feeds/tag/laptops",
        "https://www.techradar.com/feeds/tag/headphones",
        "https://www.techradar.com/feeds/tag/printers",
        "https://www.techradar.com/feeds/tag/keyboards",
        "https://www.techradar.com/feeds/tag/speakers",
        "https://www.techradar.com/feeds/tag/phones",
    ),
    "Android Authority": ("https://www.androidauthority.com/feed/",),
    "MacRumors": ("https://www.macrumors.com/macrumors.xml",),
    "SoundGuys": ("https://www.soundguys.com/feed/",),
    "What Hi-Fi?": ("https://www.whathifi.com/feeds/all",),
    "PCWorld": ("https://www.pcworld.com/feed",),
    "Tom's Hardware": (
        "https://www.tomshardware.com/feeds/all",
        "https://www.tomshardware.com/feeds/tag/keyboards",
        "https://www.tomshardware.com/feeds/tag/gaming-mice",
    ),
    "TechPowerUp": ("https://www.techpowerup.com/rss/news", "https://www.techpowerup.com/rss/reviews"),
    "PC Gamer": ("https://www.pcgamer.com/rss/", "https://www.pcgamer.com/feeds/tag/hardware/"),
    "KitGuru": ("https://www.kitguru.net/feed/",),
}

EXCERPT_CHARS = 280
KEEP_DAYS = 90
KEEP_PRINTERS_DAYS = 400  # printers make the news a few times a year
KEEP_PER_GROUP = 90

# Foreign sales, gift lists, puzzles and business news help nobody who buys here.
_SKIP = re.compile(
    r"\b(?:deals?|discount(?:s|ed)?|coupons?|promo codes?|save (?:up to )?(?:over|big|\d+%)|\d+% off|off at amazon|record low|exclusive code|sale|black friday"
    r"|cyber monday|prime day|boxing day|giveaway|win an?|gift(?:s| guide| ideas?)|quiz|wordle|crossword|how to watch|live stream|podcast|newsletter|wallpapers?"
    r"|earnings|shares|stock market|lawsuit|sues?|data ?cent(?:er|re)s?|hyperscalers?|counterfeit|recycling|cartridge collection|lowest price|all-time low|cheapest)\b"
    r"|(?:\$|£|€)\d[\d,.]* (?:cheaper|less|off\b)|\bsave (?:up to )?(?:\$|£|€)|\b(?:drops?|falls?|down) to (?:just )?(?:\$|£|€)",
    re.IGNORECASE,
)
_KINDS = (
    ("guide", r"^(?:the )?\d* ?best\b|\bbest .{3,60}\b(?:20\d\d|for|tested|you can buy)\b|buying guide|\bvs\.?\b|\bcompared\b|\bwhich .{3,60}should you\b"),
    ("review", r"\b(?:reviews?|reviewed|hands-on|tested|i (?:tried|tested|used)|benchmarks?)\b"),
    ("leak", r"\b(?:leaks?|leaked|rumou?r(?:s|ed)?|reportedly|tipped|tipster|spotted|teases?|teased|teaser|alleged(?:ly)?|could|might|may|expected|coming soon|renders?)\b"),
    ("launch", r"\b(?:launch(?:es|ed)?|announce[sd]?|unveil(?:s|ed)?|introduc(?:es|ed)|releases?d?|debuts?|now available|goes on sale|arrives?|official(?:ly)?|reveals?|revealed)\b"),
)
_KIND = [(kind, re.compile(pattern, re.IGNORECASE)) for kind, pattern in _KINDS]


def plain(html: str) -> str:
    """Visible text of an HTML fragment on one line."""
    text = " ".join(BeautifulSoup(html or "", "html.parser").get_text(" ").split())
    return re.sub(r" (?=[.,;:!?](?:\s|$))", "", text)


def shorten(text: str, limit: int = EXCERPT_CHARS) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def kind_of(title: str) -> str:
    return next((kind for kind, pattern in _KIND if pattern.search(title)), "news")


def picture_of(entry) -> str:
    """The address of the picture a feed offers with a story."""
    offered = [item.get("url", "") for item in (*entry.get("media_content", []), *entry.get("media_thumbnail", []))]
    offered += [item.get("href", "") for item in entry.get("links", []) if str(item.get("type", "")).startswith("image/")]
    html = " ".join([entry.get("summary", ""), *(part.get("value", "") for part in entry.get("content", []))])
    offered += [image["src"] for image in BeautifulSoup(html, "html.parser").select("img[src]")[:1]]
    return _fitting(next((item for item in offered if item.startswith("https://") and len(item) < 500), ""))


def _fitting(address: str) -> str:
    """The same picture in a size that is sharp in a list and quick to load, where the site offers one."""
    address = re.sub(r"(cdn\.mos\.cms\.futurecdn\.net/\w+)-\d+-80\.", r"\1-650-80.", address)
    address = re.sub(r"(fdn\.gsmarena\.com/\S+)/-\d+x\d+/", r"\1/", address)
    return re.sub(r"(/wp-content/uploads/\S+)-150x150\.", r"\1.", address)


def parse_feed(xml: bytes, source: str, today: date) -> list[Article]:
    """The entries of one feed that are about something the hub covers."""
    articles = []
    for entry in feedparser.parse(xml).entries:
        title, url = plain(entry.get("title", "")), entry.get("link", "")
        if not title or not url.startswith("http") or _SKIP.search(title):
            continue
        groups = groups_in(title)
        if not groups:
            continue
        stamp = entry.get("published_parsed") or entry.get("updated_parsed")
        at = datetime(*stamp[:6], tzinfo=timezone.utc) if stamp else None
        published = at.date() if at else today
        articles.append(
            Article(
                id="A" + hashlib.sha256(url.encode()).hexdigest()[:6],
                title=title,
                url=url,
                source=source,
                published=min(published, today),
                at=at if published <= today else None,
                image=picture_of(entry),
                excerpt=shorten(plain(entry.get("summary", ""))),
                kind=kind_of(title),
                groups=groups,
            )
        )
    return articles


def merge(old: list[Article], new: list[Article], today: date) -> list[Article]:
    """Newest first, one entry per link and per headline. Every section keeps its own share."""
    kept: dict[str, Article] = {}
    titles: set[str] = set()
    counts = dict.fromkeys(GROUPS, 0)
    for article in sorted([*new, *old], key=lambda item: (item.published, item.at.isoformat() if item.at else ""), reverse=True):
        headline = re.sub(r"\W+", " ", article.title.lower()).strip()
        days = KEEP_PRINTERS_DAYS if "printers" in article.groups else KEEP_DAYS
        if article.id in kept or headline in titles or article.published < today - timedelta(days=days):
            continue
        if all(counts[group] >= KEEP_PER_GROUP for group in article.groups):
            continue
        for group in article.groups:
            counts[group] += 1
        kept[article.id] = article
        titles.add(headline)
    return list(kept.values())


def collect(today: date, fetcher: Fetcher | None = None) -> list[Article]:
    """Read every feed. A site that fails is reported and skipped."""

    def read_source(item) -> list[Article]:
        source, urls = item
        local = fetcher or Fetcher()  # one per site, so the pause is per site
        found: list[Article] = []
        for url in urls:
            try:
                articles = parse_feed(local.get(url).content, source, today)
            except ValueError as error:
                print(f"{source}: {error}: {url}")
                continue
            print(f"{source}: {len(articles)} articles from {url}")
            found.extend(articles)
        return found

    with ThreadPoolExecutor(max_workers=8) as pool:
        return [article for batch in pool.map(read_source, FEEDS.items()) for article in batch]


def main() -> None:
    today = datetime.now(timezone.utc).date()
    path = DATA_DIR / "articles.json"
    old = [Article(**item) for item in read_json(path, [])]
    articles = merge(old, collect(today), today)
    write_json(path, [article.model_dump(mode="json", exclude_defaults=True) for article in articles])
    counts = {group: sum(group in article.groups for article in articles) for group in GROUPS}
    print(f"Saved {len(articles)} articles: {counts}")


if __name__ == "__main__":
    main()

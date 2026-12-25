"""HTML pieces of the page. Every text that comes from data or a model is escaped here."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from html import escape
from typing import TYPE_CHECKING

from advisor.builder import LABELS, Build
from advisor.categories import CATEGORIES, GROUPS
from advisor.data import Article, Market, Product
from advisor.specs import display_name, short_name, specs_of
from advisor.wording import AR, EN, listed, money, nice_date, say, spec

if TYPE_CHECKING:
    from advisor.graph import Answer

VERDICTS = {"buy": "buy", "wait": "wait", "skip": "skip", "build": "make", "info": "info"}  # the sentence of each verdict
# A name, a price or a headline in Latin letters or digits inside an Arabic sentence.
_LATIN = re.compile(r"[A-Za-z0-9$“](?:[^\u0600-\u06ff]*[A-Za-z0-9%+)”\"!?])?")
KINDS = {"news": "News", "launch": "Launch", "leak": "Rumor or leak", "review": "Review", "guide": "Guide"}
# Names of Material Symbols, the icon font that comes with Streamlit.
ICONS = {
    "phones": "smartphone", "laptops": "computer", "headphones": "headphones", "earbuds": "earbuds_2", "speakers": "speaker",
    "keyboards": "keyboard", "mice": "mouse", "printers": "print", "pc": "memory",
}
SHORT = {**GROUPS, "pc": "PC Parts"}


def icon(name: str) -> str:
    return f'<span class="mi" aria-hidden="true">{name}</span>'


def link(url: str, text: str, css: str = "", full: bool = False) -> str:
    if not url.startswith(("https://", "http://")):
        return escape(text)
    style = f' class="{css}"' if css else ""
    style += f' title="{escape(text)}"' if full else ""  # a long headline is cut after two lines
    return f'<a{style} href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(text)}</a>'


def sentence(text: str, language: str = EN) -> str:
    """Text of an answer. In an Arabic one every Latin name keeps its own direction, so "S26+" does not become "+S26"."""
    if language != AR:
        return escape(text)
    out, end = [], 0
    for found in _LATIN.finditer(text):
        name = found.group()
        if name.endswith(")") and name.count(")") > name.count("("):
            name = name[:-1]  # this one closes a bracket of the Arabic text
        out += [escape(text[end:found.start()]), f'<bdi dir="ltr">{escape(name)}</bdi>']
        end = found.start() + len(name)
    return "".join([*out, escape(text[end:])])


def heading(plain: str, colored: str, text: str = "") -> str:
    """The title of a page: the last words in the brand color."""
    below = f"<p>{escape(text)}</p>" if text else ""
    return f'<div class="heading"><h1>{escape(plain)} <em>{escape(colored)}</em></h1>{below}</div>'


# ---------- news ----------


def ago(article: Article, now: datetime) -> str:
    """How long ago a story came out. Feeds without a clock time only have the day."""
    if article.at is None:
        days = (now.date() - article.published).days
        return "Today" if days <= 0 else "Yesterday" if days == 1 else f"{days} days ago"
    minutes = int((now - article.at) / timedelta(minutes=1))
    if minutes < 1:
        return "Just now"
    if minutes < 60:
        return f"{minutes} min ago"
    if minutes < 24 * 60:
        return f"{minutes // 60} hour{'s' if minutes >= 120 else ''} ago"
    days = minutes // (24 * 60)
    return f"{days} day{'s' if days > 1 else ''} ago"


def picture(article: Article) -> str:
    """The picture from the feed, on a tile that shows the section when the picture does not load."""
    group = article.groups[0] if article.groups else "pc"
    image = f'<img src="{escape(article.image)}" alt="" loading="lazy">' if article.image.startswith("https://") else ""
    return f"{icon(ICONS[group])}{image}"


def story_html(article: Article, now: datetime, new: bool = False) -> str:
    group = article.groups[0] if article.groups else ""
    meta = [f"<span>{escape(article.source)}</span>"]
    if article.kind != "news":
        meta.append(f"<span>{KINDS[article.kind]}</span>")
    if group:
        meta.append(f"<span>{icon(ICONS[group])}{escape(SHORT[group])}</span>")
    badge = '<b class="new">New</b>' if new else ""
    return (
        f'<div class="story"><div class="thumb">{picture(article)}{badge}</div><div class="body">{link(article.url, article.title, "title", full=True)}'
        f'<div class="meta">{"<i>·</i>".join(meta)}<span class="time">{icon("schedule")}{ago(article, now)}</span></div></div></div>'
    )


def deals_html(products: list[Product], market: Market) -> str:
    """Discounts in the stores, in the same rows as the stories."""
    rows = []
    for item in products:
        group = CATEGORIES[item.category].group
        rows.append(
            f'<li class="story"><div class="thumb tile">{icon(ICONS[group])}<b class="new">{item.discount_pct}% off</b></div>'
            f'<div class="body">{link(item.url, display_name(item), "title")}'
            f'<div class="meta"><span>{escape(item.store)}</span><i>·</i><span>{icon(ICONS[group])}{escape(CATEGORIES[item.category].plural)}</span></div></div>'
            f'<div class="cost"><strong>{escape(market.money(item.price))}</strong><s>{escape(market.money(item.was))}</s></div></li>'
        )
    return f'<ul class="deals">{"".join(rows)}</ul>'


def trending_html(stories: list[tuple[Article, int]]) -> str:
    rows = "".join(
        f'<li><b>{number}</b>{link(article.url, article.title)}'
        f'<span class="thumb">{picture(article)}</span></li>'
        for number, (article, _) in enumerate(stories, 1)
    )
    return f'<div class="trending"><h2><span aria-hidden="true">🔥</span>Trending Now</h2><ol>{rows}</ol></div>'


def short_list_html(stories: list[Article], now: datetime) -> str:
    """Headlines only, for the notifications."""
    rows = "".join(f'<li>{link(item.url, item.title)}<small>{escape(item.source)}, {ago(item, now).lower()}</small></li>' for item in stories)
    return f'<ul class="short">{rows}</ul>'


# ---------- prices ----------


def products_html(products: list[Product], market: Market, language: str = EN) -> str:
    rows = []
    for item in products:
        specs = listed(language, [spec(language, label, value) for label, value in specs_of(item.category, item.name).shown])
        # Stores put the specs into the names of these, and they are written out below.
        name = display_name(item) if item.category in ("laptop", "phone") else short_name(item.name)
        was = f"<s>{escape(money(language, market, item.was))}</s>" if item.discount_pct else ""
        off = f'<b class="off">{say(language, "off", percent=item.discount_pct)}</b>' if item.discount_pct else ""
        rows.append(
            f'<li><span class="tile">{icon(ICONS[CATEGORIES[item.category].group])}</span>'
            f'<div class="what">{link(item.url, name)}{f"<small>{sentence(specs, language)}</small>" if specs else ""}</div>'
            f'<div class="cost"><strong>{escape(money(language, market, item.price))}</strong>{was}{off}<small>{escape(item.store)}</small></div></li>'
        )
    return f'<ul class="products">{"".join(rows)}</ul>'


def compare_html(products: list[Product], reviews: dict[str, list[Article]], market: Market) -> str:
    """Products side by side. A row appears when at least one of them has a value for it."""
    lowest = min(item.price for item in products)
    specs: list[dict[str, str]] = []
    for item in products:
        found: dict[str, str] = {}
        for label, value in specs_of(item.category, item.name).shown:
            found[label] = f"{found[label]}, {value}" if label in found else value
        specs.append(found)
    several = len({item.price for item in products}) > 1
    head = "".join(f"<th>{link(item.url, display_name(item))}</th>" for item in products)
    rows = [("Price", [
        f'<strong>{escape(market.money(item.price))}</strong>{"<b class=off>Lowest price</b>" if several and item.price == lowest else ""}' for item in products
    ])]
    rows.append(("Store", [escape(item.store) for item in products]))
    if any(item.discount_pct for item in products):
        rows.append(("Discount", [f"{item.discount_pct}% off {escape(market.money(item.was))}" if item.discount_pct else "None" for item in products]))
    for label in dict.fromkeys(label for found in specs for label in found):
        rows.append((label, [escape(found.get(label, "Not in the store's name")) for found in specs]))
    if any(reviews.get(item.id) for item in products):
        rows.append(("Reviews", ["<br>".join(link(one.url, one.source) for one in reviews.get(item.id, [])[:3]) or "None yet" for item in products]))
    body = "".join(f"<tr><th>{escape(label)}</th>{''.join(f'<td>{cell}</td>' for cell in cells)}</tr>" for label, cells in rows)
    return f'<div class="compare"><table><thead><tr><td></td>{head}</tr></thead><tbody>{body}</tbody></table></div>'


# ---------- answers ----------


def answer_html(answer: Answer, product: Product | None, market: Market) -> str:
    """The verdict, what to buy and for how much, the reasons with their sources, and the warnings."""
    advice, language = answer.advice, answer.language
    parts = [f'<div class="verdict">{say(language, VERDICTS[advice.verdict])}</div>', headline_html(advice.headline, language)]
    build = next((item for item in answer.builds if item.id == advice.build_id), None)
    if product is not None:
        parts.append(products_html([product], market, language))
    if build is not None:
        parts.append(build_html(build, market, language))
    if advice.reasons:
        parts.append(points_html(advice.reasons, answer.sources, language))
    if advice.notes:
        parts.append(notes_html(advice.notes, language))
    return "".join(parts)


def headline_html(text: str, language: str = EN) -> str:
    return f'<div class="headline">{sentence(text, language)}</div>'


def notes_html(notes: list[str], language: str = EN) -> str:
    return f'<ul class="notes">{"".join(f"<li>{sentence(note, language)}</li>" for note in notes)}</ul>'


def build_html(build: Build, market: Market, language: str = EN) -> str:
    """The parts of a PC as a receipt."""
    rows = "".join(
        f"<tr><th>{say(language, LABELS[part.kind])}</th><td>{link(part.product.url, display_name(part.product, 70))}<small>{escape(part.product.store)}</small></td>"
        f"<td>{escape(money(language, market, part.product.price))}</td></tr>"
        for part in build.parts
    )
    total = f'<tr><th>{say(language, "total")}</th><td></td><td>{escape(money(language, market, build.total))}</td></tr>'
    return f'<table class="build"><tbody>{rows}</tbody><tfoot>{total}</tfoot></table>'


def points_html(points, sources: dict, language: str = EN) -> str:
    """Statements, each with links to the sources behind it."""
    rows = []
    for point in points:
        links = [
            listed(language, [
                link(sources[key].url, _source_name(sources[key], point.text)),
                *([nice_date(language, sources[key].date)] if sources[key].date else []),
            ])
            for key in point.source_ids
            if key in sources
        ]
        rows.append(f'<li>{sentence(point.text, language)}<span class="from">{"<br>".join(dict.fromkeys(links))}</span></li>')
    return f'<ul class="reasons">{"".join(rows)}</ul>'


def _source_name(source, text: str) -> str:
    name, _, rest = source.title.partition(": ")
    if rest and rest in text:
        return name  # the statement already quotes the headline or names the product
    return source.title if len(source.title) <= 90 else source.title[:88].rsplit(" ", 1)[0] + "…"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)

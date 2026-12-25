"""The shared desk of one question: what was asked, what was found, what was saved.

The agents never talk to each other directly. They read facts through their
tools, and those tools write down every source they hand out. A submitted answer
may only use what is on that list.
"""

import re
from datetime import date
from threading import Lock
from typing import Literal

from pydantic import BaseModel, Field

from advisor import wording
from advisor.arabic import in_english, is_arabic
from advisor.builder import Build
from advisor.data import Article, Product, Store
from advisor.search import find, shortlist
from advisor.specs import display_name
from advisor.text import amounts_in, is_english, new_numbers, numbers_in, overstates, percents_in, words

# The specialists, in the order their results are shown.
SPECIALISTS = {
    "news_agent": "News agent",
    "timing_agent": "Timing agent",
    "reviews_agent": "Reviews agent",
    "prices_agent": "Prices agent",
    "specs_agent": "Specs agent",
    "deals_agent": "Deals agent",
    "builder_agent": "PC builder agent",
}
MAX_TEAM = 4  # specialists per question, to stay inside a free key's limits

Verdict = Literal["buy", "wait", "skip", "build", "info"]


class Plan(BaseModel):
    """What the supervisor understood, and who it sends the question to. Amounts are in the local currency."""

    on_topic: bool = True
    reply: str = ""
    category: str | None = None  # an id from CATEGORIES, or pc_build
    products: list[str] = Field(default_factory=list)  # as the user names them
    maker: str = ""
    budget: float | None = None
    offered_price: float | None = None
    use: str = ""
    needs: list[str] = Field(default_factory=list)
    agents: list[str] = Field(default_factory=list)


class Point(BaseModel):
    """One statement with the sources behind it."""

    text: str = Field(description="One short sentence, in the language of answer_in")
    source_ids: list[str] = Field(description="IDs returned by your tools, for example A1b2c3")


class Findings(BaseModel):
    points: list[Point] = Field(default_factory=list)
    failed: str = ""


class Advice(BaseModel):
    """The final answer, after every check."""

    verdict: Verdict
    headline: str
    product_id: str | None = None
    build_id: str | None = None
    reasons: list[Point] = Field(default_factory=list)
    alternative_ids: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    by_rules: bool = False  # True when the agents failed and the rules answered


class Source(BaseModel):
    id: str
    title: str
    url: str
    date: str = ""


class Desk:
    """State shared by the agents of one run. The specialists run in parallel."""

    def __init__(self, store: Store, question: str, history: list[str], today: date):
        self.store = store
        self.question = question
        self.asked = in_english(question)  # what the fixed rules read. The same text when the question is in English
        self.language = wording.language_of(question)
        self.history = history
        self.today = today
        self.plan: Plan | None = None
        self.findings: dict[str, Findings] = {}
        self.builds: list[Build] = []
        self.advice: Advice | None = None
        self.sources: dict[str, Source] = {}
        self.statements: dict[str, Point] = {}  # sentences the agents may use as they are
        self._found: dict[str, tuple[list[Product], list[Product]]] = {}
        self._focus: list[Product] | None = None
        self._lock = Lock()

    # ---------- the language of the answer ----------

    def say(self, key: str, **values) -> str:
        return wording.say(self.language, key, **values)

    def money(self, value: float) -> str:
        return wording.money(self.language, self.store.market, value)

    def wrong_language(self, text: str) -> str:
        """The language a text should have been in, or nothing when it is in the language of the question."""
        if self.language == wording.AR:
            return "" if is_arabic(text) else "Arabic"
        return "" if is_english(text) else "English"

    # ---------- facts the tools hand out ----------

    def add_source(self, source: Source) -> str:
        with self._lock:
            self.sources[source.id] = source
        return source.id

    def cite(self, item: Product | Article) -> str:
        if isinstance(item, Article):
            return self.add_source(Source(id=item.id, title=f"{item.source}: {item.title}", url=item.url, date=item.published.isoformat()))
        return self.add_source(Source(id=item.id, title=f"{item.store}: {display_name(item)}", url=item.url, date=item.seen_on.isoformat()))

    def articles_read(self) -> list[Article]:
        """Articles handed out so far."""
        with self._lock:
            known = set(self.sources)
        return [article for article in self.store.articles if article.id in known]

    def lookup(self, name: str) -> tuple[list[Product], list[Product]]:
        """Store products with this name, and variants of it."""
        if name not in self._found:
            category = self.plan.category if self.plan else None
            self._found[name] = find(name, self.store, category)
        return self._found[name]

    def focus(self) -> list[Product]:
        """The products this question is about: the ones named, or the best fitting ones."""
        if self._focus is None:
            plan = self.plan or Plan()
            chosen: list[Product] = []
            for name in plan.products:
                exact, variants = self.lookup(name)
                pool = exact or variants
                if pool:
                    chosen.append(min(pool, key=lambda item: item.price))
            if not plan.products and plan.category and plan.category != "pc_build":
                chosen = shortlist(self.store, plan.category, self.today, plan.budget, plan.use, plan.needs, plan.maker)
            self._focus = list({item.id: item for item in chosen}.values())
        return self._focus

    # ---------- ready statements ----------

    def state(self, points: list[Point]) -> list[dict]:
        """Keep statements the agents may use, and return them with the IDs to choose them by."""
        rows = []
        with self._lock:
            for point in points:
                known = next((key for key, value in self.statements.items() if value.text == point.text), None)
                key = known or f"S{len(self.statements) + 1}"
                self.statements.setdefault(key, point)
                rows.append({"id": key, "text": point.text})
        return list({row["id"]: row for row in rows}.values())

    def choose(self, statement_ids: list[str], most: int = 4) -> tuple[list[Point], list[str]]:
        """The statements behind these IDs, and what is wrong with the list."""
        ids = list(dict.fromkeys(item.strip() for item in statement_ids))
        errors = []
        unknown = [item for item in ids if item not in self.statements]
        if unknown:
            errors.append(f"unknown statement IDs {unknown}, use IDs from the statements you were given")
        if len(ids) > most:
            errors.append(f"choose {most} statements at most")
        return [self.statements[item] for item in ids if item in self.statements], errors

    # ---------- checks on what the agents write ----------

    def check_points(self, points: list[Point]) -> list[str]:
        """Problems with sentences an agent wrote about articles. Empty means they can be saved."""
        errors = []
        for number, point in enumerate(points, start=1):
            where = f"point {number}"
            unknown = [source_id for source_id in point.source_ids if source_id not in self.sources]
            if not point.text.strip():
                errors.append(f"{where} is empty")
            if unknown or not point.source_ids:
                errors.append(f"{where} cites unknown source IDs {unknown}" if unknown else f"{where} has no source_ids")
                continue
            cited = [article for article in self.store.articles if article.id in point.source_ids]
            told = " ".join(f"{article.title} {article.excerpt} {article.published:%Y %B} {article.published.day}" for article in cited)
            extra = new_numbers(point.text, told)
            if cited and extra:
                errors.append(f"{where} has {extra}, which its article does not say. Copy model names and numbers from the article")
            if any(overstates(article.title, point.text) for article in cited):
                errors.append(f"{where} calls it announced or confirmed, but the article only reports it. Say it is a report or a rumor")
            if point.text.strip() and (language := self.wrong_language(point.text)):
                errors.append(f"{where} must be written in {language}")
        return errors

    def check_headline(self, text: str, chosen: list[Point], names: list[str]) -> list[str]:
        """The headline is the one sentence the advisor writes alone, so its numbers must come from somewhere."""
        errors = []
        if not text.strip():
            errors.append("the headline is empty")
        if len(text) > 220:
            errors.append("the headline is too long, write one short sentence")
        lines = [self.question, self.asked, *self.history, *map(in_english, self.history)]
        asked = {number for line in lines for number in numbers_in(line)}
        read = in_english(text)
        # A number of its own is a price. The one in "i7-13700KF" is part of a name.
        prices = {number for part in re.findall(r"(?<![\w-])\d[\d.,]*(?:\s?k\b|(?!\w))", read) for number in numbers_in(part) if len(re.sub(r"\D", "", part)) > 4 or "," in part}
        if percents_in(read) or (amounts_in(read) or prices) and not prices <= asked:
            errors.append("take the prices and percentages out of the headline, the statements show them. Send the corrected headline again")
        extra = new_numbers(text, " ".join([*lines, *names, *(point.text for point in chosen)]))
        if extra:
            errors.append(f"the headline has {extra}, which is in no statement and no product name")
        if text.strip() and (language := self.wrong_language(text)):
            errors.append(f"the headline must be written in {language}")
        return errors

    def names_product(self, text: str, product: Product) -> bool:
        """True when a sentence names this product well enough to recognise it."""
        name = [word for word in words(display_name(product)) if len(word) > 1][:5]
        said = set(words(text)) | set(words(in_english(text)))
        return sum(word in said for word in name) >= min(2, len(name))

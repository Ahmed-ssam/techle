"""Answers by fixed rules, for demo mode and for any agent that does not finish."""

import re

from advisor import facts
from advisor.builder import builds_for
from advisor.categories import BUILD
from advisor.data import Article, Product
from advisor.desk import MAX_TEAM, Desk, Plan, Point
from advisor.search import articles_about, reviews_of, section_articles
from advisor.specs import card_of, display_name
from advisor.text import as_written, budget_in, clean, names_in, offered_in, topic_in, words
from advisor.wording import join, nice_date, things

NEED_WORDS = {
    "wireless": r"\bwireless\b|\bbluetooth\b|\bwi-?fi\b",
    "wired": r"\bwired\b",
    "noise cancelling": r"noise[- ]cancel|\banc\b",
    "mechanical": r"\bmechanical\b",
    "rgb": r"\brgb\b",
    "all-in-one": r"all[- ]in[- ]one|\bscan(?:s|ner|ning)?\b|\bcop(?:y|ier|ies)\b",
    "ink tank": r"\bink ?tank\b|\brefill",
    "laser": r"\blaser\b",
    "touch": r"\btouch ?screen\b|2[- ]in[- ]1",
    "portable": r"\bportable\b",
    "5g": r"\b5g\b",
}
_USES = {
    "gaming": r"\bgam(?:e|es|ing|er)\b|\bfps\b|esports",
    "ai": r"\bai\b|\bllms?\b|machine learning|deep learning|local models?",
    "design": r"edit(?:ing)?\b|render|blender|3d\b|photoshop|premiere|autocad|design|architect",
    "study": r"\bstud(?:y|ying|ent|ents)\b|college|university|school",
    "office": r"\boffice\b|\bwork\b|business|browsing",
}
MAKERS = (
    "apple samsung xiaomi redmi oppo vivo realme honor huawei infinix tecno nokia motorola hp dell lenovo asus acer msi gigabyte sony jbl anker soundcore"
    " philips logitech razer redragon hyperx corsair steelseries keychron fantech canon epson brother nvidia amd intel edifier"
).split()
_NEWS = re.compile(r"\bnews\b|\blatest\b|\bnewest\b|what(?:'?s| is| are)(?: the)? new|\bnew in\b|this week|\bhappening\b|\brumou?rs?\b|\bleaks?\b|\bannounce|\bupcoming\b|\bcoming (?:out|soon)\b|\bces\b", re.IGNORECASE)
_WAIT = re.compile(r"\bwait\b|\bnow or\b|\bnew(?:er)? model\b|\bprices? (?:go|going|rise|drop|increase)", re.IGNORECASE)
_DEALS = re.compile(r"\bdeals?\b|\bdiscounts?\b|\boffers?\b|\bon sale\b|\bcheapest\b", re.IGNORECASE)
_REVIEWS = re.compile(r"\breviews?\b|\bworth\b|\bgood\b|\bbest\b|\bbetter\b", re.IGNORECASE)
_FOLLOW_UP = re.compile(
    r"^(?:and|but|so|or|why|ok(?:ay)?)\b|\b(?:what|how) about\b|\binstead\b|\bcheaper\b|\b(?:it|its|that|those|them|these|this one|other|others|else|which one|alternatives?|now|wait)\b",
    re.IGNORECASE,
)
_TECH = re.compile(r"\btech\b|\belectronics?\b|\bgadgets?\b|\bdevices?\b", re.IGNORECASE)


def _known_words(desk: Desk) -> frozenset[str]:
    found = {word for product in desk.store.products for word in words(product.name)}
    # Products that are only in the news so far have names too.
    found |= {word for article in desk.store.articles for word in words(article.title) if re.search(r"\d", word)}
    return frozenset(found)


def read_question(desk: Desk) -> dict:
    """What the user wrote plainly. This also overrules the supervisor, which can misread a number."""
    question = desk.asked
    return {
        "category": topic_in(question),
        "products": [as_written(name, question) for name in names_in(question, _known_words(desk))],
        "budget": budget_in(question),
        "offered_price": offered_in(question),
        "use": next((use for use, pattern in _USES.items() if re.search(pattern, clean(question))), ""),
        "needs": [need for need, pattern in NEED_WORDS.items() if re.search(pattern, clean(question))],
        "maker": next((maker for maker in MAKERS if maker in words(question)), ""),
    }


def pick_agents(desk: Desk, plan: Plan) -> list[str]:
    """The specialists a question needs, most important first."""
    question = desk.asked
    if plan.category == BUILD:
        return ["builder_agent", "timing_agent", "deals_agent"]
    wanted = []
    if _NEWS.search(question) and plan.budget is None and plan.offered_price is None:
        wanted += ["news_agent", "timing_agent"]
        if plan.products:
            wanted.append("prices_agent")
        return wanted
    if _DEALS.search(question):
        wanted.append("deals_agent")
    if plan.budget is not None or plan.offered_price is not None or plan.products or _DEALS.search(question):
        wanted.append("prices_agent")
    if len(plan.products) > 1 or not plan.products or plan.needs:
        wanted.append("specs_agent")
    if _WAIT.search(question) or plan.offered_price is not None:
        wanted.append("timing_agent")
    if _REVIEWS.search(question) or len(plan.products) > 0:
        wanted.append("reviews_agent")
    return list(dict.fromkeys([*wanted, "prices_agent"]))[:MAX_TEAM]


def guess_plan(desk: Desk) -> dict:
    """The supervisor's job without a model. A follow-up keeps what the earlier question said."""
    plan = Plan(**read_question(desk))
    known = plan.category or plan.products
    says_something = plan.category or plan.products or plan.budget or plan.offered_price or plan.use or plan.needs or plan.maker
    if desk.history and not (plan.category and plan.products) and (says_something or _FOLLOW_UP.search(desk.asked)):
        earlier = Plan(**guess_plan(Desk(desk.store, desk.history[-1], desk.history[:-1], desk.today)))
        follows = plan.category in (None, earlier.category) and not plan.products
        if follows and earlier.on_topic:
            plan.category = plan.category or earlier.category
            plan.budget = plan.budget or (earlier.budget if plan.offered_price is None else None)
            plan.products = plan.products or (earlier.products if not plan.maker else [])
            plan.use, plan.needs = plan.use or earlier.use, plan.needs or earlier.needs
            known = known or plan.category or plan.products
    if plan.products and plan.category is None:
        hits = [item for name in plan.products for group in desk.lookup(name) for item in group]
        plan.category = hits[0].category if hits else None
    if not known and not (_NEWS.search(desk.asked) and _TECH.search(desk.asked)):
        return {"on_topic": False, "reply": desk.say("off_topic")}
    plan.agents = pick_agents(desk, plan)
    return plan.model_dump(exclude={"reply"})


# ---------- the specialists ----------


def quote(desk: Desk, article: Article) -> Point:
    return Point(text=desk.say("story", source=article.source, date=nice_date(desk.language, article.published), title=article.title), source_ids=[desk.cite(article)])


def articles_for(desk: Desk, agent: str, topic: str = "") -> list[Article]:
    """The articles this agent should read first."""
    plan = desk.plan or Plan()
    names = [topic] if topic else plan.products
    named = [article for name in names for article in articles_about(name, desk.store)]
    category = plan.category
    if agent == "reviews_agent":
        own = [article for product in desk.focus()[:5] for article in reviews_of(product.name, desk.store, product.category)]
        found = [article for article in named if article.kind in ("review", "guide")] + own
        # A review of another product says nothing about the ones that were named.
        found += [] if plan.products else section_articles(desk.store, category, ("guide", "review"), 5)
    elif agent == "timing_agent":
        rise = facts.rise_report(desk, next(iter(desk.focus()), None))
        found = ([rise] if rise else []) + [article for article in named if article.kind in ("leak", "launch")]
        found += section_articles(desk.store, category, ("leak", "launch"), 8)
    else:
        fresh = section_articles(desk.store, category, limit=60)
        about_maker = [article for article in fresh if plan.maker and plan.maker in words(article.title)]
        found = named + about_maker + fresh
    return list({article.id: article for article in found}.values())[:8]


def specialist_points(desk: Desk, agent: str) -> list[Point]:
    """What a specialist would report, in the order it matters."""
    if agent == "prices_agent":
        return facts.price_points(desk)[:4]
    if agent == "specs_agent":
        return facts.spec_points(desk)[:4]
    if agent == "deals_agent":
        return facts.deal_points(desk)[:4]
    if agent == "builder_agent":
        return facts.build_points(desk)[:4]
    if agent == "timing_agent":
        ready = facts.timing_points(desk)
        cited = {source_id for point in ready for source_id in point.source_ids}
        return ready + [quote(desk, article) for article in articles_for(desk, agent) if article.id not in cited][: 3 - len(ready)]
    return [quote(desk, article) for article in articles_for(desk, agent)[:4]]


def make_builds(desk: Desk) -> None:
    plan = desk.plan or Plan()
    if not desk.builds:
        desk.builds = builds_for(desk.store, desk.today, plan.budget, plan.use or "gaming")


# ---------- the final answer ----------


def called(desk: Desk, product: Product) -> str:
    """The short name people use: "GeForce RTX 5070" instead of one maker's version of it."""
    card = card_of(product.name, desk.store.cards) if product.category == "gpu" else None
    return card.name if card else display_name(product)


def _news_answer(desk: Desk) -> dict:
    what = things(desk.language, desk.plan.category)
    points = [point for name in ("news_agent", "timing_agent", "reviews_agent") if name in desk.findings for point in desk.findings[name].points]
    points = list({tuple(point.source_ids): point for point in points}.values())
    return {"verdict": "info", "headline": desk.say("latest" if points else "no_news", what=what), "reasons": points[:4]}


def advice_args(desk: Desk) -> dict:
    """The advisor's job without a model, as arguments for submit_advice."""
    plan = desk.plan or Plan()
    timing = facts.timing_points(desk)
    if plan.category == BUILD:
        make_builds(desk)
        points = facts.build_points(desk)
        if not desk.builds:
            return {"verdict": "wait", "headline": desk.say("build_too_low"), "reasons": points[:1]}
        first = desk.builds[0]
        core = join(desk.language, [display_name(part, 45) for part in (first.part("cpu"), first.part("gpu")) if part])
        return {"verdict": "build", "headline": desk.say("build_around", core=core), "choice": first.id, "reasons": points[:4]}
    if not plan.products and plan.budget is None and any(name in desk.findings for name in ("news_agent",)):
        return _news_answer(desk)

    if _DEALS.search(desk.asked) and not plan.products and plan.offered_price is None:
        points = facts.deal_points(desk)
        if points:
            return {"verdict": "info", "headline": desk.say("biggest_discounts", what=things(desk.language, plan.category)), "reasons": points[:4]}

    rows = desk.focus()
    prices, specs = facts.price_points(desk), facts.spec_points(desk)
    found = facts.found_price(desk)
    # What was found about a product that no store has yet, for example the next iPhone.
    unsold = [name for name in plan.products if not any(desk.lookup(name))]
    coming = [quote(desk, article) for name in unsold for article in articles_about(name, desk.store)[:2]]
    if unsold and not coming:
        coming = [point for name in ("news_agent", "reviews_agent") if name in desk.findings for point in desk.findings[name].points[:2]]
    if found:
        product = found["product"]
        if found["difference"] > 0.02 * product.price:
            return {"verdict": "skip", "headline": desk.say("for_less", name=display_name(product), store=product.store), "choice": product.id, "reasons": prices[:2]}
        return {"verdict": "buy", "headline": desk.say("good_price", name=display_name(product)), "choice": product.id, "reasons": prices[:2] + timing}
    if not rows:
        if plan.products:
            return {"verdict": "info", "headline": desk.say("not_listed", names=join(desk.language, plan.products)), "reasons": coming[:3]}
        return {"verdict": "wait" if plan.budget else "info", "headline": desk.say("nothing_fits" if plan.budget else "no_prices"), "reasons": prices[:1]}
    first, others = rows[0], [item.id for item in rows[1:3]]
    if plan.budget is not None and first.price > plan.budget:
        return {"verdict": "wait", "headline": desk.say("too_expensive", name=display_name(first)), "choice": first.id, "reasons": prices[:2]}
    if len(plan.products) > 1 and len(rows) > 1:
        names = join(desk.language, [called(desk, item) for item in rows[:3]])
        return {"verdict": "info", "headline": desk.say("compared", names=names), "choice": None, "reasons": [*specs[:2], *prices[:2]], "alternatives": [item.id for item in rows[:3]]}
    own = [point for point in [*prices, *specs] if first.id in point.source_ids]
    if unsold:
        headline = desk.say("not_yet", name=called(desk, first), names=join(desk.language, unsold))
        return {"verdict": "info", "headline": headline, "choice": first.id, "reasons": [*own[:1], *coming[:2], *timing]}
    return {"verdict": "buy", "headline": desk.say("fits_best", name=display_name(first)), "choice": first.id, "reasons": (own + timing)[:4], "alternatives": others}

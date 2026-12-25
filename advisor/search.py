"""Finding products and articles by what the user calls them."""

import re
from datetime import date
from functools import lru_cache

from advisor.categories import group_of
from advisor.data import Article, Product, Store
from advisor.specs import FEATURES, display_name, rank_of, short_name, specs_of
from advisor.text import QUALIFIERS, tells_of_price_rise, words

STALE_DAYS = 7  # a price older than this gets a warning
RECENT_DAYS = 45  # what still counts as news for a decision
_GPU_QUALIFIERS = frozenset(("ti", "super", "xt", "xtx", "gre"))
_IGNORED = frozenset("5g slim edge note air flip fold max+ neo".split())
_SIZE = re.compile(r"\d+(?:gb|tb|hz|w|inch|mm|p)")


@lru_cache(maxsize=8192)
def _squeezed(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _has(word: str, known: set[str], squeezed: str) -> bool:
    return word in known or (len(word) >= 5 and bool(re.search(r"\d", word)) and word in squeezed)


def matches(query: str, products: list[Product]) -> tuple[list[Product], list[Product]]:
    """Products with every word of the query in their name, and variants of it.

    "iPhone 17" does not match an "iPhone 17 Pro", that one is a variant.
    """
    wanted = list(dict.fromkeys(words(query)))
    if not wanted:
        return [], []
    exact, variants = [], []
    for product in products:
        name = short_name(product.name)
        known = set(words(name))
        if not all(_has(word, known, _squeezed(name)) for word in wanted):
            continue
        special = _GPU_QUALIFIERS if product.category in ("gpu", "desktop") else QUALIFIERS - _GPU_QUALIFIERS
        # Only words next to the model count: "17 Pro", not "Pro" somewhere in the marketing text.
        head = set(words(name)[: len(wanted) + 5])
        extra = (head & special) - set(wanted) - (_IGNORED if product.category not in ("laptop", "earbuds") else {"slim"})
        (variants if extra else exact).append(product)
    return exact, variants


def find(query: str, store: Store, category: str | None = None) -> tuple[list[Product], list[Product]]:
    """matches() in one category, or everywhere when nothing is there. Extra words are dropped one by one."""
    pools = [store.in_category(category)] if category and store.in_category(category) else []
    pools.append(store.products)
    asked = words(query)
    loose = [word for word in asked if re.search(r"\d", word) and not _SIZE.fullmatch(word) or word in QUALIFIERS]
    lines = [word for word in asked if not _SIZE.fullmatch(word)]
    for pool in pools:
        for attempt in dict.fromkeys((" ".join(asked), " ".join(lines))):
            exact, variants = matches(attempt, pool)
            if exact or variants:
                return exact, variants
    # "Sony XM6": the brand may be missing in the store's name, the model number may not.
    if any(len(word) >= 4 and re.search(r"[a-z]", word) and re.search(r"\d", word) for word in loose):
        return matches(" ".join(loose), pools[0])
    return [], []


def is_stale(product: Product, today: date) -> bool:
    return (today - product.seen_on).days > STALE_DAYS


def cheapest_per_store(products: list[Product]) -> list[Product]:
    """The lowest price of each store, cheapest first."""
    lowest: dict[str, Product] = {}
    for product in sorted(products, key=lambda item: item.price):
        lowest.setdefault(product.store, product)
    return list(lowest.values())


def one_per_name(products: list[Product]) -> list[Product]:
    """The cheapest entry of each product, so ten colors do not fill the list."""
    best: dict[str, Product] = {}
    for product in sorted(products, key=lambda item: item.price):
        best.setdefault(_squeezed(display_name(product)), product)
    return list(best.values())


def brand(product: Product) -> str:
    known = words(product.name)
    return known[0] if known else ""


def shortlist(
    store: Store, category: str, today: date, budget: float | None = None, use: str = "", needs: list[str] | None = None,
    maker: str = "", limit: int = 5,
) -> list[Product]:
    """The best fitting products, best first, from more than one brand.

    What the user asked for comes first, then the specs in the name. Products
    without specs in their name are ordered by how well they use the budget.
    """
    needs = [need for need in needs or [] if need in FEATURES]
    pool = [item for item in one_per_name(store.in_category(category)) if not is_stale(item, today)]
    if maker:
        pool = [item for item in pool if maker.lower() in item.name.lower()] or pool
    if budget is not None:
        pool = [item for item in pool if item.price <= budget]
    if not pool:
        return []
    middle = sorted(item.price for item in pool)[len(pool) // 2]
    # Only the section's own reviews are compared, there are far fewer of them than products.
    reviews = [article for article in section_articles(store, category, ("review", "guide"), limit=100)]
    reviewed = {item.id for item in pool if any(about(article, item.name) for article in reviews)}

    def fit(item: Product) -> tuple:
        met = sum(need in specs_of(category, item.name).features for need in needs)
        rank = rank_of(item, use, store.cards)
        if category in ("laptop", "phone", "gpu") and budget is not None:
            return (met, rank, item.discount_pct, -item.price)
        if category in ("laptop", "phone", "gpu"):
            return (met, rank / item.price, item.discount_pct, -item.price)
        near = item.price / budget if budget is not None else 1 - abs(item.price - middle) / max(item.price, middle)
        return (met, item.id in reviewed, round(near, 1), rank, item.discount_pct)

    chosen, brands = [], {}
    ordered = sorted(pool, key=fit, reverse=True)
    for item in ordered:
        if brands.get(brand(item), 0) < 2:
            chosen.append(item)
            brands[brand(item)] = brands.get(brand(item), 0) + 1
        if len(chosen) == limit:
            break
    return chosen


@lru_cache(maxsize=8192)
def _model_words(name: str) -> tuple[frozenset[str], frozenset[str]]:
    """The words of a name that a headline about it must have: model numbers, and the line or brand."""
    known = words(short_name(name))[:6]
    models = {word for word in known if re.search(r"\d", word) and not _SIZE.fullmatch(word)}
    # "Pro" right after the number is part of the model: a review of the iPhone 17 is not one of the 17 Pro.
    for before, word in zip(known, known[1:]):
        if before in models and word in QUALIFIERS - _IGNORED:
            models.add(word)
    models = frozenset(models)
    return models, frozenset(word for word in known if word.isalpha() and len(word) > 2) - QUALIFIERS


def about(article: Article, name: str) -> bool:
    """True when an article is about this product and not about its bigger brother."""
    models, lines = _model_words(name)
    title = frozenset(words(article.title)) if models else frozenset()
    if not models or not models <= title or not lines & title:
        return False
    return not ((title & QUALIFIERS) - set(words(name)) - _IGNORED - {"mini", "edge"})


def articles_about(name: str, store: Store) -> list[Article]:
    return [article for article in store.articles if about(article, name)]


def reviews_of(name: str, store: Store, category: str) -> list[Article]:
    return [article for article in articles_about(name, store) if article.kind in ("review", "guide")]


def section_articles(store: Store, category: str | None, kinds: tuple[str, ...] = (), limit: int = 10) -> list[Article]:
    """The newest articles of a section, all sections when there is no category."""
    group = group_of(category) if category else None
    return [
        article for article in store.articles
        if (group is None or group in article.groups) and (not kinds or article.kind in kinds)
    ][:limit]


def price_rise(store: Store, category: str | None, today: date, name: str = "") -> Article | None:
    """The newest report that prices of this product or its category are about to go up."""
    for article in section_articles(store, category, limit=200):
        if (today - article.published).days > RECENT_DAYS or not tells_of_price_rise(article.title):
            continue
        makers = {"amd", "radeon", "nvidia", "geforce", "intel", "apple", "iphone", "samsung", "galaxy", "xiaomi", "sony", "logitech", "hp", "lenovo", "asus"}
        named = makers & set(words(article.title))
        if not named or not name or named & set(words(name)):
            return article
    return None

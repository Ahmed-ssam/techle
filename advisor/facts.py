"""Every sentence with a price, a percentage or a spec in it is written here, never by a model.

The agents choose which of these sentences matter for the question.
"""

from advisor.categories import BUILD, CATEGORIES, PARTS
from advisor.data import Article, Product
from advisor.desk import Desk, Plan, Point, Source
from advisor.search import cheapest_per_store, is_stale, one_per_name, price_rise, shortlist
from advisor.specs import card_of, display_name, specs_of
from advisor.wording import feature, join, listed, nice_date, spec, things

USE_WORDS = {"gaming": "gaming", "design": "design and editing", "ai": "AI work", "study": "study", "office": "office work"}


def _plan(desk: Desk) -> Plan:
    return desk.plan or Plan()


# ---------- prices ----------


def found_price(desk: Desk) -> dict | None:
    """How the price the user found compares with the lowest store price of the same product."""
    plan = _plan(desk)
    if not plan.offered_price or not plan.products:
        return None
    exact, _ = desk.lookup(plan.products[0])
    if not exact:
        return None
    lowest = min(exact, key=lambda item: item.price)
    return {"product": lowest, "price": plan.offered_price, "difference": plan.offered_price - lowest.price}


def _found_points(desk: Desk) -> list[Point]:
    found = found_price(desk)
    if not found:
        return []
    lowest, difference = found["product"], found["difference"]
    key = "found_same" if abs(difference) < 1 else "found_below" if difference < 0 else "found_above"
    text = desk.say(key, difference=desk.money(abs(difference)), price=desk.money(lowest.price), name=display_name(lowest), store=lowest.store)
    return [Point(text=text, source_ids=[desk.cite(lowest)])]


def _same(desk: Desk, product: Product) -> list[Product]:
    """The same product in every store: by the user's words when it was named, by its own name otherwise."""
    for name in _plan(desk).products:
        exact, variants = desk.lookup(name)
        if product in (exact or variants):
            return exact or variants
    return desk.lookup(display_name(product))[0] or [product]


def price_point(desk: Desk, product: Product) -> Point:
    offers = cheapest_per_store([item for item in _same(desk, product) if not is_stale(item, desk.today)]) or [product]
    first = offers[0]
    if first.price > product.price:
        first = product
    values = {"name": display_name(product), "price": desk.money(first.price), "store": first.store}
    others = [item for item in offers if item.store != first.store]
    if others:
        text = desk.say("lowest_of_two", **values, other=others[0].store, other_price=desk.money(others[0].price))
    else:
        text = desk.say("only_store" if product.category in CATEGORIES else "lowest", **values)
    return Point(text=text, source_ids=[desk.cite(item) for item in (first, *others[:1])])


def _launch_point(desk: Desk, product: Product) -> list[Point]:
    """Graphics cards have an official US price to compare with."""
    card = card_of(product.name, desk.store.cards) if product.category == "gpu" else None
    if card is None:
        return []
    launch = desk.store.market.from_usd(card.msrp_usd)
    change = round(100 * (product.price / launch - 1))
    key = "launch_above" if change > 0 else "launch_below" if change < 0 else "launch_equal"
    source = desk.add_source(Source(id=f"CHIP-{card.id}", title=f"{card.brand} {card.name}", url=card.spec_url))
    text = desk.say(key, name=card.name, price=desk.money(product.price), percent=abs(change), usd=f"{card.msrp_usd:,.0f}", launch=desk.money(launch))
    return [Point(text=text, source_ids=[desk.cite(product), source])]


def _budget_points(desk: Desk) -> list[Point]:
    plan, money = _plan(desk), desk.money
    if plan.budget is None or plan.category in (None, BUILD):
        return []
    fitting = [item for item in desk.focus() if item.price <= plan.budget]
    points = [
        Point(
            text=desk.say("fits_budget", name=display_name(item), price=money(item.price), store=item.store, left=money(plan.budget - item.price)),
            source_ids=[desk.cite(item)],
        )
        for item in fitting
    ]
    if fitting or plan.products:
        points += [
            Point(text=desk.say("over_budget", name=display_name(item), over=money(item.price - plan.budget)), source_ids=[desk.cite(item)])
            for item in desk.focus() if item.price > plan.budget
        ]
        return points
    cheapest = min(desk.store.in_category(plan.category), key=lambda item: item.price, default=None)
    if cheapest is None:
        return []
    text = desk.say("none_fit", what=things(desk.language, plan.category), budget=money(plan.budget), name=display_name(cheapest), price=money(cheapest.price))
    return [Point(text=text, source_ids=[desk.cite(cheapest)])]


def _difference_point(desk: Desk) -> list[Point]:
    rows = desk.focus()
    if len(_plan(desk).products) < 2 or len(rows) < 2:
        return []
    low, high = sorted(rows[:2], key=lambda item: item.price)
    if high.price == low.price:
        return []
    text = desk.say("difference", low=display_name(low), high=display_name(high), price=desk.money(high.price - low.price))
    return [Point(text=text, source_ids=[desk.cite(low), desk.cite(high)])]


def price_points(desk: Desk) -> list[Point]:
    points = _found_points(desk) + _difference_point(desk)
    if _plan(desk).budget is not None:
        points += _budget_points(desk)
    for product in desk.focus():
        # Without a named product the budget sentence already gives price and store.
        if _plan(desk).products or _plan(desk).budget is None:
            points.append(price_point(desk, product))
        points += _launch_point(desk, product)
    return points


# ---------- specs ----------


def spec_points(desk: Desk) -> list[Point]:
    plan, points = _plan(desk), []
    rows = desk.focus()
    if plan.category == "gpu" or any(item.category == "gpu" for item in rows):
        points += _speed_points(desk, [item for item in rows if item.category == "gpu"])
    for product in rows:
        specs = specs_of(product.category, product.name)
        met = [need for need in plan.needs if need in specs.features]
        name, language = display_name(product), desk.language
        if met:
            points.append(Point(text=desk.say("as_asked", name=name, needs=join(language, [feature(language, need) for need in met])), source_ids=[desk.cite(product)]))
        rest = [spec(language, label, value) for label, value in specs.shown if value.lower() not in met and value.lower().removesuffix(" storage") not in name.lower()]
        if rest and product.category != "gpu":
            points.append(Point(text=desk.say("specs", name=name, specs=listed(language, rest)), source_ids=[desk.cite(product)]))
        missing = [need for need in plan.needs if need not in specs.features]
        if missing and product is rows[0]:
            needs = listed(language, [feature(language, need) for need in missing])
            points.append(Point(text=desk.say("not_mentioned", name=name, needs=needs), source_ids=[desk.cite(product)]))
    return points


def _speed_points(desk: Desk, rows: list[Product]) -> list[Point]:
    """How fast graphics cards are against each other, from a published test."""
    known = [(item, card) for item in rows if (card := card_of(item.name, desk.store.cards))]
    if not known:
        return []
    raw = desk.store.performance_source
    test = desk.add_source(Source(id="PERF", title=raw.get("title", "GPU benchmark"), url=raw.get("url", ""), date=raw.get("as_of", "")))
    points = []
    first = known[0][1]
    for _, card in known[1:3]:
        if card.id == first.id:
            continue
        fast, slow = sorted((first, card), key=lambda item: item.gaming["1440p"], reverse=True)
        gain = round(100 * (fast.gaming["1440p"] / slow.gaming["1440p"] - 1))
        text = desk.say("faster" if gain else "equally_fast", fast=fast.name, slow=slow.name, percent=gain)
        points.append(Point(text=text, source_ids=[test]))
    for _, card in known[:3]:
        source = desk.add_source(Source(id=f"CHIP-{card.id}", title=f"{card.brand} {card.name}", url=card.spec_url))
        points.append(Point(text=desk.say("card", name=card.name, memory=card.vram_gb, watts=card.power_w), source_ids=[source]))
    return list({point.text: point for point in points}.values())


# ---------- deals ----------


def deals(desk: Desk, limit: int = 5) -> list[Product]:
    """The biggest discounts that fit the question."""
    plan = _plan(desk)
    if plan.category in CATEGORIES:
        pool = shortlist(desk.store, plan.category, desk.today, plan.budget, plan.use, plan.needs, plan.maker, limit=40)
    elif plan.category == BUILD:
        pool = [item for kind in PARTS for item in desk.store.in_category(kind)]
    else:
        pool = [item for item in desk.store.products if plan.budget is None or item.price <= plan.budget]
    pool = [item for item in one_per_name(pool) if 8 <= item.discount_pct <= 60 and not is_stale(item, desk.today)]
    return sorted(pool, key=lambda item: item.discount_pct, reverse=True)[:limit]


def deal_points(desk: Desk) -> list[Point]:
    return [
        Point(
            text=desk.say("deal", store=item.store, name=display_name(item), price=desk.money(item.price), percent=item.discount_pct, was=desk.money(item.was)),
            source_ids=[desk.cite(item)],
        )
        for item in deals(desk)
    ]


# ---------- timing ----------


def rise_report(desk: Desk, product: Product | None = None) -> Article | None:
    plan = _plan(desk)
    category = product.category if product else plan.category
    return price_rise(desk.store, category, desk.today, product.name if product else " ".join(plan.products))


def timing_points(desk: Desk) -> list[Point]:
    """Said in plain words here, because "delay the increase to January" is easy to read as "cheaper in January"."""
    article = rise_report(desk, next(iter(desk.focus()), None))
    if article is None:
        return []
    return [Point(text=desk.say("prices_rise", date=nice_date(desk.language, article.published)), source_ids=[desk.cite(article)])]


# ---------- PC builds ----------


def build_points(desk: Desk) -> list[Point]:
    plan, money, points = _plan(desk), desk.money, []
    for build in desk.builds:
        ids = [desk.cite(part.product) for part in build.parts]
        cpu, gpu = build.part("cpu"), build.part("gpu")
        core = desk.say("core_card", cpu=display_name(cpu, 45), gpu=display_name(gpu, 45)) if gpu else desk.say("core_built_in", cpu=display_name(cpu, 45))
        left = max((plan.budget or 0) - build.total, 0)
        text = desk.say("build_left" if left else "build", id=build.id, title=desk.say(build.title), core=core, total=money(build.total), left=money(left))
        points.append(Point(text=text, source_ids=ids[:1] + ([desk.cite(gpu)] if gpu else [])))
    if desk.builds:
        first = desk.builds[0]
        points.append(Point(text=desk.say("watts", id=first.id, watts=first.watts), source_ids=[desk.cite(first.part("psu"))]))
        if first.part("gpu"):
            points += _launch_point(desk, first.part("gpu"))
        ready = ready_made(desk)
        if ready:
            points.append(Point(text=desk.say("ready_made", store=ready.store, name=display_name(ready), price=money(ready.price)), source_ids=[desk.cite(ready)]))
    elif plan.budget:
        points.append(Point(text=desk.say("no_build", budget=money(plan.budget)), source_ids=[]))
    return points


def ready_made(desk: Desk) -> Product | None:
    """The best whole computer near the price of our first build."""
    plan = _plan(desk)
    top = plan.budget or (desk.builds[0].total if desk.builds else None)
    pool = [
        item for item in desk.store.in_category("desktop")
        if not is_stale(item, desk.today) and (top is None or 0.6 * top <= item.price <= top)
        and (plan.use != "gaming" or specs_of("desktop", item.name).values.get("chip"))
    ]
    return max(pool, key=lambda item: item.price, default=None)


# ---------- what the user must hear ----------


def notes_for(desk: Desk, product: Product | None) -> list[str]:
    """Warnings the app always shows, whatever the agents wrote."""
    plan, notes = _plan(desk), []
    unknown = [name for name in plan.products if not any(desk.lookup(name))]
    if unknown:
        notes.append(desk.say("no_price", names=listed(desk.language, unknown)))
    for name in plan.products:
        exact, variants = desk.lookup(name)
        if variants and not exact:
            notes.append(desk.say("closest", name=name, closest=display_name(min(variants, key=lambda item: item.price))))
    found = found_price(desk)
    if found and found["difference"] < 0:
        notes.append(desk.say("too_cheap"))
    if product is not None:
        if plan.budget is not None and product.price > plan.budget and not (found and found["price"] <= plan.budget):
            notes.append(desk.say("costs_more", over=desk.money(product.price - plan.budget)))
        if is_stale(product, desk.today):
            notes.append(desk.say("old_price", date=nice_date(desk.language, product.seen_on)))
        if plan.use == "ai" and product.category == "gpu" and "geforce" not in product.name.lower() and "rtx" not in product.name.lower():
            notes.append(desk.say("ai_card"))
    return notes


def build_notes(desk: Desk) -> list[str]:
    return [desk.say("part_prices"), desk.say("check_size")]

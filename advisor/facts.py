"""Every sentence with a price, a percentage or a spec in it is written here, never by a model.

The agents choose which of these sentences matter for the question.
"""

from advisor.categories import BUILD, CATEGORIES, PARTS
from advisor.data import Article, Product
from advisor.desk import Desk, Plan, Point, Source
from advisor.search import cheapest_per_store, is_stale, one_per_name, price_rise, shortlist
from advisor.specs import card_of, display_name, specs_of
from advisor.text import join, nice_date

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
    money = desk.store.market.money
    name = display_name(lowest)
    if abs(difference) < 1:
        text = f"The price you found is the same as the lowest one in the stores we follow, {money(lowest.price)} for the {name} at {lowest.store}."
    else:
        side = "below" if difference < 0 else "above"
        text = f"The price you found is {money(abs(difference))} {side} the lowest one in the stores we follow: {money(lowest.price)} for the {name} at {lowest.store}."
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
    money, first = desk.store.market.money, offers[0]
    if first.price > product.price:
        first = product
    text = f"The lowest price for the {display_name(product)} is {money(first.price)} at {first.store}"
    others = [item for item in offers if item.store != first.store]
    if others:
        text += f". {others[0].store} asks {money(others[0].price)}"
    elif product.category in CATEGORIES:
        text += ", the only store we follow that has it"
    return Point(text=text + ".", source_ids=[desk.cite(item) for item in (first, *others[:1])])


def _launch_point(desk: Desk, product: Product) -> list[Point]:
    """Graphics cards have an official US price to compare with."""
    card = card_of(product.name, desk.store.cards) if product.category == "gpu" else None
    if card is None:
        return []
    market = desk.store.market
    launch = market.from_usd(card.msrp_usd)
    change = round(100 * (product.price / launch - 1))
    how = f"{change}% above" if change > 0 else f"{-change}% below" if change < 0 else "equal to"
    source = desk.add_source(Source(id=f"CHIP-{card.id}", title=f"{card.brand} {card.name}", url=card.spec_url))
    text = f"The {card.name} at {market.money(product.price)} is {how} its US launch price of ${card.msrp_usd:,.0f}, about {market.money(launch)} before shipping and taxes."
    return [Point(text=text, source_ids=[desk.cite(product), source])]


def _budget_points(desk: Desk) -> list[Point]:
    plan, money = _plan(desk), desk.store.market.money
    if plan.budget is None or plan.category in (None, BUILD):
        return []
    fitting = [item for item in desk.focus() if item.price <= plan.budget]
    points = [
        Point(text=f"The {display_name(item)} is {money(item.price)} at {item.store}, which leaves {money(plan.budget - item.price)} of your budget.", source_ids=[desk.cite(item)])
        for item in fitting
    ]
    if fitting or plan.products:
        points += [
            Point(text=f"The {display_name(item)} costs {money(item.price - plan.budget)} more than your budget.", source_ids=[desk.cite(item)])
            for item in desk.focus() if item.price > plan.budget
        ]
        return points
    cheapest = min(desk.store.in_category(plan.category), key=lambda item: item.price, default=None)
    if cheapest is None:
        return []
    what = CATEGORIES[plan.category].plural.lower()
    return [
        Point(text=f"No {what} in the stores we follow fit {money(plan.budget)}. The cheapest is the {display_name(cheapest)} at {money(cheapest.price)}.", source_ids=[desk.cite(cheapest)])
    ]


def _difference_point(desk: Desk) -> list[Point]:
    rows = desk.focus()
    if len(_plan(desk).products) < 2 or len(rows) < 2:
        return []
    low, high = sorted(rows[:2], key=lambda item: item.price)
    if high.price == low.price:
        return []
    text = f"The {display_name(low)} costs {desk.store.market.money(high.price - low.price)} less than the {display_name(high)}."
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
        name = display_name(product)
        if met:
            points.append(Point(text=f"The {name} is listed as {join([need.upper() if need == "5g" else need for need in met])}, as you asked.", source_ids=[desk.cite(product)]))
        rest = [value for _, value in specs.shown if value.lower() not in met and value.lower().removesuffix(" storage") not in name.lower()]
        if rest and product.category != "gpu":
            points.append(Point(text=f"{name}: {', '.join(rest)}.", source_ids=[desk.cite(product)]))
        missing = [need for need in plan.needs if need not in specs.features]
        if missing and product is rows[0]:
            points.append(Point(text=f"The store page name of the {name} does not mention: {', '.join(missing)}. Check it before you buy.", source_ids=[desk.cite(product)]))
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
        text = f"The {fast.name} is about {gain}% faster than the {slow.name} in games at 1440p." if gain else f"The {fast.name} and the {slow.name} are equally fast in games at 1440p."
        points.append(Point(text=text, source_ids=[test]))
    for _, card in known[:3]:
        source = desk.add_source(Source(id=f"CHIP-{card.id}", title=f"{card.brand} {card.name}", url=card.spec_url))
        points.append(Point(text=f"The {card.name} has {card.vram_gb} GB of video memory and draws up to {card.power_w} W.", source_ids=[source]))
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
    money = desk.store.market.money
    return [
        Point(
            text=f"{item.store} sells the {display_name(item)} for {money(item.price)}, {item.discount_pct}% under its own regular price of {money(item.was)}.",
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
    text = f"A report of {nice_date(article.published)} says prices are going up, so waiting may cost more."
    return [Point(text=text, source_ids=[desk.cite(article)])]


# ---------- PC builds ----------


def build_points(desk: Desk) -> list[Point]:
    plan, money, points = _plan(desk), desk.store.market.money, []
    for build in desk.builds:
        ids = [desk.cite(part.product) for part in build.parts]
        cpu, gpu = build.part("cpu"), build.part("gpu")
        core = display_name(cpu, 45) + (f" with the {display_name(gpu, 45)}" if gpu else " with its built-in graphics")
        left = f", which leaves {money(plan.budget - build.total)}" if plan.budget and plan.budget > build.total else ""
        points.append(Point(text=f"Build {build.id} ({build.title[0].lower()}{build.title[1:]}): {core}, {money(build.total)} for all the parts{left}.", source_ids=ids[:1] + ([desk.cite(gpu)] if gpu else [])))
    if desk.builds:
        first = desk.builds[0]
        supply = first.part("psu")
        points.append(
            Point(text=f"The parts of build {first.id} draw about {first.watts} W by our estimate, and its power supply is chosen with a third to spare.", source_ids=[desk.cite(supply)])
        )
        if first.part("gpu"):
            points += _launch_point(desk, first.part("gpu"))
        ready = ready_made(desk)
        if ready:
            points.append(Point(text=f"Ready-made instead: {ready.store} sells the {display_name(ready)} for {money(ready.price)}.", source_ids=[desk.cite(ready)]))
    elif plan.budget:
        points.append(Point(text=f"No complete set of new parts in the stores we follow fits {money(plan.budget)}.", source_ids=[]))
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
    plan, money, notes = _plan(desk), desk.store.market.money, []
    unknown = [name for name in plan.products if not any(desk.lookup(name))]
    if unknown:
        notes.append(f"No current price in the stores we follow for: {', '.join(unknown)}.")
    for name in plan.products:
        exact, variants = desk.lookup(name)
        if variants and not exact:
            notes.append(f"The stores have no plain “{name}”. The closest is the {display_name(min(variants, key=lambda item: item.price))}.")
    found = found_price(desk)
    if found and found["difference"] < 0:
        notes.append("A price below every store deserves a second look: make sure it is new, has a local warranty, and is not tied to buying something else.")
    if product is not None:
        if plan.budget is not None and product.price > plan.budget and not (found and found["price"] <= plan.budget):
            notes.append(f"It costs {money(product.price - plan.budget)} more than your budget.")
        if is_stale(product, desk.today):
            notes.append(f"This price is from {nice_date(product.seen_on)}. Check it before you buy.")
        if plan.use == "ai" and product.category == "gpu" and "geforce" not in product.name.lower() and "rtx" not in product.name.lower():
            notes.append("Many AI tools are made for NVIDIA cards first. Check that yours support this card.")
    return notes


def build_notes(desk: Desk) -> list[str]:
    return [
        "Prices are for each part on its own. Some stores ask less for a graphics card when you buy the whole PC from them.",
        "Before you order, check on the store pages that the graphics card and the cooler fit inside the case.",
    ]

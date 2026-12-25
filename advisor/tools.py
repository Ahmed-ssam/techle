"""The tools of the agents. Each tool returns facts with their source IDs, or a line that starts with ERROR."""

import json
from collections.abc import Callable

from langchain_core.tools import BaseTool, tool

from advisor import facts, fallback
from advisor.arabic import in_english
from advisor.categories import BUILD, CATEGORIES
from advisor.data import Article, Product
from advisor.desk import MAX_TEAM, SPECIALISTS, Advice, Desk, Findings, Plan, Point, Verdict
from advisor.search import articles_about, find
from advisor.specs import FEATURES, display_name, specs_of
from advisor.text import words

USES = ("gaming", "study", "office", "design", "ai", "")


def _error(problems: list[str]) -> str:
    return "ERROR: nothing was saved. " + "; ".join(problems)


def _reply(data) -> str:
    return json.dumps(data, ensure_ascii=False)


def brief(desk: Desk, product: Product) -> dict:
    row = {"id": product.id, "name": display_name(product), "price": round(product.price), "store": product.store}
    line = specs_of(product.category, product.name).line()
    return row | ({"specs": line} if line else {}) | ({"discount_pct": product.discount_pct} if product.discount_pct else {})


def _read(desk: Desk, articles: list[Article]) -> list[dict]:
    rows = []
    for article in articles:
        row = {"id": desk.cite(article), "date": article.published.isoformat(), "source": article.source, "kind": article.kind, "title": article.title}
        rows.append(row | ({"excerpt": article.excerpt[:180]} if article.excerpt else {}))
    return rows


# ---------- supervisor ----------


def supervisor_tools(desk: Desk) -> list[BaseTool]:
    @tool
    def submit_plan(
        on_topic: bool,
        reply: str = "",
        category: str = "",
        products: list[str] | None = None,
        maker: str = "",
        budget: float | None = None,
        offered_price: float | None = None,
        use: str = "",
        needs: list[str] | None = None,
        agents: list[str] | None = None,
    ) -> str:
        """Save how the question is understood and who works on it.

        category: one of the ids you were given, or pc_build for a whole computer, or empty for all electronics.
        products: only products the user names, for example ["iPhone 17", "Galaxy S26"], always in Latin letters. maker: only a brand the user asks for.
        budget and offered_price: numbers in local money. offered_price is a price the user already found for a product.
        use: gaming, study, office, design, ai or empty. needs: only features the user asks for.
        """
        if not on_topic:
            reply = reply.strip()
            desk.plan = Plan(on_topic=False, reply=desk.say("off_topic") if not reply or desk.wrong_language(reply) else reply)
            return "Saved."
        errors = []
        if category and category != BUILD and category not in CATEGORIES:
            errors.append(f"category must be one of {[*CATEGORIES, BUILD]} or empty")
        unknown = [name for name in agents or [] if name not in SPECIALISTS]
        if unknown:
            errors.append(f"unknown agents {unknown}, choose from {list(SPECIALISTS)}")
        if errors:
            return _error(errors)
        plan = Plan(
            category=category or None,
            products=[name for name in map(in_english, products or []) if name.strip()][:4],
            maker=in_english(maker).strip(),
            budget=budget or None,
            offered_price=offered_price or None,
            use=use if use in USES else "",
            needs=[need for need in needs or [] if need in FEATURES],
            agents=list(dict.fromkeys(agents or [])),
        )
        desk.plan = settle(desk, plan)
        return "Saved."

    return [submit_plan]


def settle(desk: Desk, plan: Plan) -> Plan:
    """What the user wrote plainly wins over what the model understood, and the team covers the question."""
    said = fallback.read_question(desk)
    for field in ("budget", "offered_price"):
        if said[field] is not None:
            setattr(plan, field, said[field])
    if said["offered_price"] is not None:
        plan.budget = None
    if said["category"] == BUILD or plan.category is None and said["category"]:
        plan.category = said["category"]
    if said["use"]:
        plan.use = said["use"]
    plan.needs = list(dict.fromkeys([*plan.needs, *said["needs"]]))
    if not plan.maker:
        plan.maker = said["maker"] if not plan.products else ""
    # "iPhone 17 256GB" says more than the "iPhone 17" a model makes of it.
    plan.products = [next((full for full in said["products"] if set(words(name)) < set(words(full))), name) for name in plan.products]
    desk.plan = plan  # so that lookups use the right category
    if plan.products and plan.category is None:
        hits = [item for name in plan.products for group in find(name, desk.store) for item in group]
        plan.category = hits[0].category if hits else None
    must = fallback.pick_agents(desk, plan)
    if plan.category == BUILD:
        plan.agents = [name for name in plan.agents if name not in ("prices_agent", "specs_agent", "reviews_agent")]
    # The first agent of the rules is the one the question cannot do without.
    team = [must[0], *plan.agents] if plan.agents else must
    if (plan.budget is not None or plan.offered_price is not None or plan.products) and plan.category != BUILD:
        team.insert(1, "prices_agent")
    plan.agents = list(dict.fromkeys(team))[:MAX_TEAM]
    return plan


# ---------- specialists ----------


def _submit_statements(desk: Desk, agent: str) -> BaseTool:
    @tool
    def submit_findings(statement_ids: list[str]) -> str:
        """Save the 1 to 4 statements that matter most for this question, the most important first."""
        points, errors = desk.choose(statement_ids)
        if not points and not errors:
            errors.append("choose at least one statement")
        if errors:
            return _error(errors)
        desk.findings[agent] = Findings(points=points)
        return "Saved."

    return submit_findings


def _submit_articles(desk: Desk, agent: str) -> BaseTool:
    @tool
    def submit_findings(points: list[Point]) -> str:
        """Save 1 to 3 points. Each is one short sentence in the language of answer_in, with the IDs of the articles it comes from."""
        errors = desk.check_points(points)
        if not points:
            errors.append("write at least one point, or say what the newest article is about")
        if len(points) > 3:
            errors.append("write 3 points at most")
        if errors:
            return _error(errors)
        desk.findings[agent] = Findings(points=points)
        return "Saved."

    return submit_findings


def _article_search(desk: Desk, agent: str) -> BaseTool:
    @tool
    def search_articles(topic: str) -> str:
        """Search the collected articles for a product, for example "Galaxy S26"."""
        found = fallback.articles_for(desk, agent, in_english(topic))
        return _reply(_read(desk, found)) if found else "ERROR: no articles about this. Use the ones you have."

    return search_articles


def _product_search(desk: Desk) -> BaseTool:
    @tool
    def search_products(name: str) -> str:
        """Find a product in the Egyptian stores by name, for example "iPhone 17 256GB"."""
        exact, variants = desk.lookup(in_english(name))
        rows = [brief(desk, item) for item in sorted(exact or variants, key=lambda item: item.price)[:5]]
        return _reply(rows) if rows else "ERROR: no store lists this. Use the statements you have."

    return search_products


_STATEMENTS: dict[str, Callable[[Desk], list[Point]]] = {
    "prices_agent": facts.price_points,
    "specs_agent": facts.spec_points,
    "deals_agent": facts.deal_points,
    "builder_agent": facts.build_points,
}


def specialist_tools(desk: Desk, agent: str) -> list[BaseTool]:
    """The submit tool, and a search tool when the first lookup did not cover a product the user named.

    Models like to search again for what they were just given, which costs a request each time.
    """
    submit = _submit_statements(desk, agent) if agent in _STATEMENTS else _submit_articles(desk, agent)
    named = desk.plan.products if desk.plan else []
    if agent in _STATEMENTS:
        return [_product_search(desk), submit] if any(not any(desk.lookup(name)) for name in named) else [submit]
    return [_article_search(desk, agent), submit] if any(not articles_about(name, desk.store) for name in named) else [submit]


def first_lookup(desk: Desk, agent: str) -> dict:
    """What this agent would look up first anyway.

    It is sent with the question, which saves one of its two model requests. A
    free Groq key allows 100 requests a day for each model.
    """
    if agent == "builder_agent":
        fallback.make_builds(desk)
    if agent in _STATEMENTS:
        return {"statements": desk.state(_STATEMENTS[agent](desk)[:12])}
    return {"articles": _read(desk, fallback.articles_for(desk, agent))}


# ---------- advisor ----------


def _cannot_buy(desk: Desk, product: Product | None) -> list[str]:
    """Reasons why the verdict may not be buy."""
    plan = desk.plan or Plan()
    if product is None:
        return ["buy needs a product, put its id in choice"]
    found = facts.found_price(desk)
    if found and found["product"].id == product.id:
        if found["difference"] > 0.02 * product.price:
            return ["the user's price is higher than in a store, so the verdict is skip"]
        return []
    if plan.budget is not None and product.price > plan.budget:
        return [f"the {display_name(product)} costs more than the budget, choose one that fits or say wait"]
    return []


def advisor_tools(desk: Desk) -> list[BaseTool]:
    @tool
    def submit_advice(verdict: Verdict, headline: str, statement_ids: list[str], choice: str = "", alternatives: list[str] | None = None) -> str:
        """Save the final answer.

        verdict: buy, wait, skip (the price the user found is too high), build (a PC build) or info (news, comparisons, questions).
        headline: one clear sentence with the answer, in the language of answer_in. No prices and no percentages in it, only the user's own budget.
        statement_ids: 2 to 4 statements that support it. choice: the id of the recommended product, or of the build.
        alternatives: ids of up to 2 other products.
        """
        plan = desk.plan or Plan()
        headline = " ".join(headline.split())
        points, errors = desk.choose(statement_ids)
        given = {item.id: item for item in desk.focus()}
        given |= {item.id: item for item in desk.store.products if item.id in desk.sources}
        builds = {build.id: build for build in desk.builds}
        product, build = given.get(choice), builds.get(choice)
        if choice and not product and not build:
            errors.append(f"unknown choice {choice}, use an id from candidates" + (f" or {list(builds)}" if builds else ""))
        if not points and desk.statements and verdict != "info":
            errors.append("choose at least one statement")
        if build and verdict != "build" or verdict == "build" and not build:
            errors.append("the verdict build goes with the id of a build in choice, and with nothing else")
        names = [display_name(item) for item in given.values()] + [display_name(part.product) for item in desk.builds for part in item.parts]
        errors += desk.check_headline(headline, points, names)
        if verdict == "buy":
            errors += _cannot_buy(desk, product)
            if product and not desk.names_product(headline, product):
                errors.append(f"the headline must name the product in choice, the {display_name(product)}")
        if verdict == "skip" and not plan.offered_price:
            errors.append("skip is only for a price the user found")
        found = facts.found_price(desk)
        if found and verdict in ("skip", "wait") and found["difference"] <= 0:
            errors.append("the user's price is not higher than the lowest store price, so choose buy or info")
        if verdict == "wait" and product and not _cannot_buy(desk, product) and facts.rise_report(desk, product):
            errors.append("a price increase is reported for this, so waiting may cost more. Choose buy, or info and say prices may go up")
        if errors:
            return _error(errors)
        others = [item for item in dict.fromkeys(alternatives or []) if item in given and item != choice][:2]
        save_advice(desk, Advice(verdict=verdict, headline=headline, product_id=product.id if product else None, build_id=build.id if build else None, reasons=points, alternative_ids=others))
        return "Saved."

    return [submit_advice]


def save_advice(desk: Desk, advice: Advice) -> None:
    """Add what the user has to hear, whether or not an agent chose it."""
    product = desk.store.product(advice.product_id)
    found = facts.found_price(desk)
    needed = facts.price_points(desk)[:1] if found else []
    if product is not None and advice.verdict in ("buy", "wait"):
        needed += facts.timing_points(desk)
    known = {point.text for point in advice.reasons} | {tuple(point.source_ids) for point in advice.reasons if point.source_ids and point.source_ids[0].startswith("A")}
    missing = [point for point in needed if point.text not in known and tuple(point.source_ids) not in known]
    advice.reasons = [*missing, *advice.reasons][:4] if found else [*advice.reasons[: 4 - len(missing)], *missing]
    advice.notes = facts.notes_for(desk, product) + (facts.build_notes(desk) if advice.build_id else [])
    desk.advice = advice

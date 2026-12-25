"""The real graph and the real tools, with scripted models instead of Groq."""

import json
from typing import Any

import groq
import httpx
import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from shop import OLD, STORE, TODAY

from advisor import facts, fallback, graph
from advisor.desk import MAX_TEAM, SPECIALISTS, Desk, Plan
from advisor.graph import Answer, ask, stream
from advisor.models import DemoModel, Models, demo_models
from advisor.tools import advisor_tools, first_lookup, specialist_tools, supervisor_tools


def desk(question="laptop under 40,000", **plan):
    item = Desk(STORE, question, [], TODAY)
    item.plan = Plan(**(plan or {"category": "laptop", "budget": 40_000}))
    return item


def demo(question, **options):
    return ask(question, STORE, today=TODAY, **options)


def agents(answer):
    return [entry["agent"] for entry in answer.log]


# ---------- whole runs ----------


@pytest.mark.parametrize(
    "question,verdict,choice,team",
    [
        ("Best laptop under 40,000 EGP for university", "buy", "Pslim", {"prices_agent", "specs_agent", "reviews_agent"}),
        ("I found an iPhone 17 256GB for 85,000 EGP, good price?", "skip", "Pip17", {"prices_agent", "timing_agent", "reviews_agent"}),
        ("I found an iPhone 17 256GB for 70,000 EGP, good price?", "buy", "Pip17", {"prices_agent", "timing_agent", "reviews_agent"}),
        ("Wireless mechanical keyboard under 4,000", "buy", "Pk616", {"prices_agent", "specs_agent"}),
        ("Build a gaming PC for 70,000", "build", "B1", {"builder_agent", "timing_agent", "deals_agent"}),
        ("RTX 5070 or RX 9070 XT?", "info", None, {"prices_agent", "specs_agent", "reviews_agent"}),
        ("What is new in phones?", "info", None, {"news_agent", "timing_agent"}),
        ("Any deals on printers?", "info", None, {"deals_agent", "prices_agent", "specs_agent"}),
        ("A phone for 1,000 EGP", "wait", None, {"prices_agent", "specs_agent"}),
        ("Should I wait for the iPhone 20 or buy the iPhone 17?", "info", "Pip17", {"prices_agent", "specs_agent", "timing_agent", "reviews_agent"}),
    ],
)
def test_questions_reach_the_right_team_and_answer(question, verdict, choice, team):
    answer = demo(question)
    assert agents(answer)[0] == "supervisor" and agents(answer)[-1] == "advisor"
    assert set(agents(answer)[1:-1]) >= team - {"reviews_agent"} and len(agents(answer)) <= MAX_TEAM + 2
    assert not any(entry["problem"] for entry in answer.log)
    assert answer.advice.verdict == verdict and (answer.advice.product_id or answer.advice.build_id) == choice
    assert answer.advice.reasons
    for reason in answer.advice.reasons:
        assert all(key in answer.sources for key in reason.source_ids)


def test_off_topic_stops_at_the_supervisor():
    answer = demo("What is the capital of France?")
    assert agents(answer) == ["supervisor"]
    assert not answer.plan.on_topic and answer.plan.reply and answer.advice is None


def test_a_follow_up_keeps_what_was_said():
    answer = demo("and for gaming?", history=["Best laptop under 70,000"])
    assert (answer.plan.category, answer.plan.budget, answer.plan.use) == ("laptop", 70_000, "gaming")
    assert answer.advice.product_id == "Ptuf"
    assert demo("what about headphones?", history=["Best laptop under 70,000"]).plan.category == "headphones"


def test_a_product_no_store_has_is_named():
    answer = demo("Is the Galaxy S30 worth it?")
    assert any("S30" in note for note in answer.advice.notes)
    assert answer.advice.verdict == "info"


def test_a_price_below_every_store_brings_a_warning():
    answer = demo("I found an iPhone 17 256GB for 50,000 EGP")
    assert "EGP 30,000 below" in answer.advice.reasons[0].text
    assert any("second look" in note for note in answer.advice.notes)


def test_progress_arrives_before_the_answer():
    steps = list(stream("RTX 5070 for 45,000 EGP?", STORE, today=TODAY))
    assert all(isinstance(step, dict) for step in steps[:-1]) and isinstance(steps[-1], Answer)


def test_an_empty_question_is_refused():
    with pytest.raises(ValueError, match="empty"):
        demo("   ")


def test_there_are_nine_agents():
    assert len(graph.PROMPTS) == 9 and set(SPECIALISTS) < set(graph.PROMPTS)


# ---------- the plan ----------


def plan(question, **args):
    item = Desk(STORE, question, [], TODAY)
    return item, supervisor_tools(item)[0].invoke({"on_topic": True} | args)


def test_what_the_user_wrote_wins_over_the_model():
    item, saved = plan("I found an iPhone 17 256GB for 85,000 EGP", category="phone", products=["iPhone 17"], budget=8500, agents=["news_agent"])
    assert saved == "Saved."
    assert item.plan.offered_price == 85_000 and item.plan.budget is None
    assert item.plan.products == ["iPhone 17 256GB"]
    assert "prices_agent" in item.plan.agents


def test_a_plan_with_unknown_names_is_refused():
    item, reply = plan("laptop", category="toaster", agents=["cook"])
    assert "category must be one of" in reply and "unknown agents" in reply and item.plan is None


def test_a_build_gets_the_builder_and_a_small_team():
    item, _ = plan("build a pc for 70,000", category="pc_build", agents=list(SPECIALISTS))
    assert item.plan.agents[0] == "builder_agent" and len(item.plan.agents) <= MAX_TEAM


# ---------- the checks on what a model submits ----------


def test_specialists_choose_statements_and_cannot_write_their_own():
    item = desk()
    ids = [row["id"] for row in first_lookup(item, "prices_agent")["statements"]]
    submit = specialist_tools(item, "prices_agent")[-1]
    assert "unknown statement IDs" in submit.invoke({"statement_ids": ["S99"]})
    assert "at least one" in submit.invoke({"statement_ids": []})
    assert "prices_agent" not in item.findings
    assert submit.invoke({"statement_ids": ids[:2]}) == "Saved."


def test_search_is_offered_only_for_a_product_that_was_not_found():
    assert len(specialist_tools(desk(), "prices_agent")) == 1
    missing = desk("Galaxy S30?", category="phone", products=["Galaxy S30"])
    search = specialist_tools(missing, "prices_agent")[0]
    assert "ERROR" in search.invoke({"name": "Galaxy S30"})
    assert "Galaxy A57" in search.invoke({"name": "Galaxy A57"})


@pytest.mark.parametrize(
    "text,ids,problem",
    [
        ("A new iPhone is coming", [], "no source_ids"),
        ("A new iPhone is coming", ["Amade-up"], "unknown source IDs"),
        ("The iPhone 20 costs $999", ["Aleak"], "999"),
        ("Apple confirmed a quad-curved display for the iPhone 20", ["Aleak"], "report or a rumor"),
        ("هاتف جديد", ["Aleak"], "in English"),
        ("", ["Aleak"], "empty"),
    ],
)
def test_news_points_stay_with_their_article(text, ids, problem):
    item = desk("phone news", category="phone")
    first_lookup(item, "news_agent")
    submit = specialist_tools(item, "news_agent")[-1]
    assert problem in submit.invoke({"points": [{"text": text, "source_ids": ids}]})
    assert "news_agent" not in item.findings
    fine = {"text": "A leaker says the iPhone 20 may get a quad-curved display.", "source_ids": ["Aleak"]}
    assert submit.invoke({"points": [fine]}) == "Saved."


def advise(item, **args):
    rows = item.state(facts.price_points(item) + facts.spec_points(item))
    args = {"verdict": "buy", "headline": "The Lenovo IdeaPad Slim 3 suits you best.", "statement_ids": [rows[0]["id"]], "choice": "Pslim"} | args
    return advisor_tools(item)[0].invoke(args)


@pytest.mark.parametrize(
    "args,problem",
    [
        ({"choice": "Pnothing"}, "unknown choice"),
        ({"choice": ""}, "needs a product"),
        ({"headline": "The Lenovo IdeaPad Slim 3 costs EGP 35,000."}, "out of the headline"),
        ({"headline": "The Lenovo IdeaPad Slim 3 is 20% faster."}, "out of the headline"),
        ({"headline": "The Lenovo IdeaPad Slim 3 beats the X99."}, "99"),
        ({"headline": "The Acer Aspire Lite is great."}, "must name the product"),
        ({"headline": "اشتر لينوفو"}, "in English"),
        ({"verdict": "skip"}, "price the user found"),
        ({"verdict": "build"}, "goes with the id of a build"),
        ({"statement_ids": []}, "at least one statement"),
    ],
)
def test_bad_advice_is_refused(args, problem):
    item = desk()
    assert problem in advise(item, **args)
    assert item.advice is None
    assert advise(item) == "Saved."


def test_the_headline_may_repeat_the_users_budget():
    item = desk()
    assert advise(item, headline="The Lenovo IdeaPad Slim 3 is the best laptop under 40,000 EGP.") == "Saved."


def test_over_budget_and_overpriced_products_cannot_be_bought():
    item = desk("which laptop for 30,000?", category="laptop", budget=30_000, products=["IdeaPad Slim 3"])
    assert "more than the budget" in advise(item)
    found = desk("iPhone 17 for 85,000", category="phone", offered_price=85_000, products=["iPhone 17"])
    assert "verdict is skip" in advise(found, choice="Pip17", headline="The Apple iPhone 17 is a good buy.")
    fair = desk("iPhone 17 for 70,000", category="phone", offered_price=70_000, products=["iPhone 17"])
    assert "not higher" in advise(fair, choice="Pip17", verdict="skip", headline="The Apple iPhone 17 costs too much.")


def test_no_waiting_when_prices_are_about_to_rise():
    item = desk("RX 9070 XT now or later?", category="gpu", products=["RX 9070 XT"])
    args = {"choice": "Pg9070", "headline": "The Radeon RX 9070 XT will be cheaper later."}
    assert "waiting may cost more" in advise(item, verdict="wait", **args)
    assert advise(item, headline="Get the Sapphire Pulse Radeon RX 9070 XT now.", choice="Pg9070") == "Saved."
    assert any("prices are going up" in reason.text for reason in item.advice.reasons)


def test_an_old_price_is_marked():
    aged = STORE.model_copy(update={"products": [item.model_copy(update={"seen_on": OLD}) for item in STORE.products]})
    item = Desk(aged, "iPhone 17?", [], TODAY)
    item.plan = Plan(category="phone", products=["iPhone 17"])
    assert any("10 December 2026" in note for note in facts.notes_for(item, aged.product("Pip17")))


def test_launch_price_of_a_card():
    item = desk("RTX 5070", category="gpu", products=["RTX 5070"])
    text = " ".join(point.text for point in facts.price_points(item))
    assert "EGP 48,000 at UpToDate. Solid Hardware asks EGP 49,500" in text
    assert "75% above its US launch price of $549, about EGP 27,450" in text


# ---------- when models fail ----------


class Scripted(DemoModel):
    """The demo model with something going wrong first."""

    fail: Any = None
    seen: list = []

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"tool_names": [tool.name for tool in tools]})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(messages)
        problem = self.fail(self, messages) if self.fail else None
        if isinstance(problem, Exception):
            raise problem
        if isinstance(problem, AIMessage):
            return ChatResult(generations=[ChatGeneration(message=problem)])
        return super()._generate(messages, stop, run_manager, **kwargs)


def refused(kind, status, headers=None, body=None):
    response = httpx.Response(status, headers=headers or {}, request=httpx.Request("POST", "https://groq.test"))
    return kind("refused", response=response, body=body)


def run(monkeypatch, main=None, workers=(None,), question="Best laptop under 40,000 EGP"):
    """Ask with scripted models. Each argument is the way that model fails."""
    monkeypatch.setattr(graph.time, "sleep", lambda seconds: None)
    item = {}

    def models(desk):
        item["models"] = Models(main=Scripted(desk=desk, fail=main, seen=[]), workers=[Scripted(desk=desk, fail=fail, seen=[]) for fail in workers])
        return item["models"]

    monkeypatch.setattr(graph, "demo_models", models)
    return demo(question), item["models"]


def test_a_worker_at_its_daily_limit_is_replaced_by_the_other(monkeypatch):
    limit = refused(groq.RateLimitError, 429, {"retry-after": "900"})
    answer, models = run(monkeypatch, workers=(lambda *_: limit, None))
    assert not any(entry["problem"] for entry in answer.log)
    assert models.workers[1].seen


def test_all_workers_at_their_limit_leave_the_work_to_the_rules(monkeypatch):
    limit = refused(groq.RateLimitError, 429, {"retry-after": "900"})
    answer, _ = run(monkeypatch, workers=(lambda *_: limit, lambda *_: limit))
    assert {entry["problem"] for entry in answer.log if entry["agent"] in SPECIALISTS} == {"rate limit"}
    assert answer.findings["prices_agent"].points and answer.advice.product_id == "Pslim" and not answer.advice.by_rules


def test_a_short_limit_is_waited_out(monkeypatch):
    calls = []

    def once(model, messages):
        calls.append(1)
        return refused(groq.RateLimitError, 429, {"retry-after": "3"}) if len(calls) == 1 else None

    answer, _ = run(monkeypatch, main=None, workers=(once,), question="Wireless keyboard under 4,000")
    assert not any(entry["problem"] for entry in answer.log)


def test_an_agent_that_only_talks_is_reminded_once(monkeypatch):
    def talk(model, messages):
        return AIMessage(content="I think the Lenovo is fine.") if "submit_advice" in model.tool_names and len(messages) <= 2 else None

    answer, models = run(monkeypatch, main=talk)
    assert answer.log[-1]["problem"] == "" and not answer.advice.by_rules


def test_an_advisor_that_never_answers_is_replaced_by_the_rules(monkeypatch):
    answer, _ = run(monkeypatch, main=lambda model, _: RuntimeError("boom") if "submit_advice" in model.tool_names else None)
    assert answer.advice.by_rules and answer.advice.product_id == "Pslim"


def test_a_wrong_key_is_reported(monkeypatch):
    with pytest.raises(groq.AuthenticationError):
        run(monkeypatch, main=lambda *_: refused(groq.AuthenticationError, 401))


def test_a_broken_tool_call_moves_to_the_next_model(monkeypatch):
    broken = refused(groq.BadRequestError, 400, body={"error": {"code": "tool_use_failed"}})
    broken.args = ("tool_use_failed",)
    answer, _ = run(monkeypatch, workers=(lambda *_: broken, None))
    assert not any(entry["problem"] for entry in answer.log)


def test_agents_get_what_they_need_in_the_first_message(monkeypatch):
    _, models = run(monkeypatch)
    message = json.loads(models.workers[0].seen[0][-1].content)
    assert message["currency"] == "EGP" and message["you"] in SPECIALISTS
    assert message.get("statements") or message.get("articles")


def test_reading_a_question_without_a_model():
    item = Desk(STORE, "Wireless noise cancelling Sony headphones under 9k for the office", [], TODAY)
    said = fallback.read_question(item)
    assert said["needs"] == ["wireless", "noise cancelling"]
    assert (said["category"], said["budget"], said["maker"], said["use"]) == ("headphones", 9_000, "sony", "office")
    assert isinstance(demo_models(item).main, DemoModel)

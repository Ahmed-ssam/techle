"""Questions in Arabic: what the rules read in them, and answers that are in Arabic from the first word to the last note."""

import json
import re

import pytest
from shop import STORE, TODAY

import ui
from advisor import facts, fallback, wording
from advisor.arabic import in_english, is_arabic
from advisor.desk import Desk, Plan, Point
from advisor.graph import ask
from advisor.models import Models
from advisor.text import new_numbers, overstates
from advisor.tools import advisor_tools, first_lookup, specialist_tools, supervisor_tools
from test_agents import Scripted


def read(question, history=()):
    return fallback.guess_plan(Desk(STORE, question, list(history), TODAY))


# ---------- reading the question ----------


@pytest.mark.parametrize(
    "question,expected",
    [
        ("أفضل لابتوب للجامعة بأقل من ٤٠٬٠٠٠ جنيه", {"category": "laptop", "budget": 40_000, "use": "study"}),
        ("عايز موبايل كويس للتصوير بأقل من 20 ألف جنيه", {"category": "phone", "budget": 20_000}),
        ("موبايل تحت عشرين ألف", {"category": "phone", "budget": 20_000}),
        ("معايا خمستلاف جنيه وعايز سماعة اذن", {"category": "earbuds", "budget": 5_000}),
        ("لابتوب للمونتاج في حدود خمسة وسبعين ألف", {"category": "laptop", "budget": 75_000, "use": "design"}),
        ("سماعة لاسلكية بعزل الضوضاء تحت 6000 جنيه", {"category": "headphones", "budget": 6_000, "needs": ["wireless", "noise cancelling"]}),
        ("كيبورد ميكانيكي لاسلكي ب 4 تلاف", {"category": "keyboard", "budget": 4_000, "needs": ["wireless", "mechanical"]}),
        ("جمعلي كمبيوتر للألعاب بـ 70 ألف", {"category": "pc_build", "budget": 70_000, "use": "gaming"}),
        ("لقيت آيفون 17 256 جيجا بـ 85 ألف جنيه، السعر ده كويس؟", {"category": "phone", "offered_price": 85_000, "budget": None, "products": ["iPhone 17 256gb"]}),
        ("وجدت ايفون 17 بسعر 52.000 جنيه", {"offered_price": 52_000, "products": ["iPhone 17"]}),
        ("كارت شاشة ار تي اكس 5070 ولا RX 9070 XT؟", {"category": "gpu", "products": ["RTX 5070", "RX 9070 XT"]}),
        ("جالاكسي اس 26 ولا آيفون 17؟", {"category": "phone", "products": ["Galaxy S26", "iPhone 17"]}),
    ],
)
def test_reading_an_arabic_question(question, expected):
    said = read(question)
    assert {key: said[key] for key in expected} == expected


@pytest.mark.parametrize(
    "question,agent",
    [("ايه الجديد في الموبايلات الأسبوع ده؟", "news_agent"), ("ما أحدث أخبار الإلكترونيات؟", "news_agent"), ("في خصومات على اللابتوبات؟", "deals_agent"), ("RX 9070 XT دلوقتي ولا استنى؟", "timing_agent")],
)
def test_the_right_agent_gets_an_arabic_question(question, agent):
    assert agent in read(question)["agents"]


def test_an_arabic_follow_up_keeps_what_was_said():
    said = read("طيب وللألعاب؟", ["أفضل لابتوب بأقل من 70 ألف"])
    assert (said["category"], said["budget"], said["use"]) == ("laptop", 70_000, "gaming")


def test_an_english_question_is_left_alone():
    question = "Best laptop under 40,000 EGP"
    assert in_english(question) == question and not is_arabic(question)


# ---------- the answer ----------


def sentences(answer):
    advice = answer.advice
    return [advice.headline, *advice.notes, *(point.text for point in advice.reasons), *(point.text for found in answer.findings.values() for point in found.points)]


@pytest.mark.parametrize(
    "question,verdict,product",
    [
        ("أفضل لابتوب بأقل من 40 ألف جنيه", "buy", "Pslim"),
        ("لقيت آيفون 17 256 جيجا بـ 85 ألف جنيه", "skip", "Pip17"),
        ("لقيت آيفون 17 256 جيجا بـ 50 ألف جنيه", "buy", "Pip17"),
        ("جمعلي كمبيوتر للألعاب بـ 70 ألف", "build", None),
        ("جمعلي كمبيوتر للألعاب بـ 5 تلاف", "wait", None),
        ("قارن بين آيفون 17 وجالاكسي A57", "info", None),
        ("كارت شاشة RTX 5070 ولا RX 9070 XT؟", "info", None),
        ("RX 9070 XT دلوقتي ولا استنى؟", "buy", "Pg9070"),
        ("استنى الايفون 20 ولا اشتري الايفون 17؟", "info", "Pip17"),
        ("ايه الجديد في الموبايلات الأسبوع ده؟", "info", None),
        ("أحسن خصومات اللابتوبات", "info", None),
        ("موبايل تحت 2000 جنيه", "wait", None),
        ("جالاكسي S30 يستاهل؟", "info", None),
    ],
)
def test_an_arabic_question_gets_an_arabic_answer(question, verdict, product):
    answer = ask(question, STORE, today=TODAY)
    assert (answer.language, answer.advice.verdict, answer.advice.product_id) == ("ar", verdict, product)
    assert not answer.advice.by_rules and not any(entry["problem"] for entry in answer.log)  # it passed the same checks as an English one
    for text in sentences(answer):
        assert is_arabic(text) and "EGP" not in text and "{" not in text


def test_off_topic_in_arabic():
    answer = ask("ما هي عاصمة فرنسا؟", STORE, today=TODAY)
    assert not answer.plan.on_topic and is_arabic(answer.plan.reply)


def test_every_sentence_has_the_same_values_in_both_languages():
    for key, (english, arabic) in wording.SENTENCES.items():
        assert set(re.findall(r"{(\w+)}", english)) == set(re.findall(r"{(\w+)}", arabic)), key
        assert is_arabic(arabic) and not is_arabic(english), key


@pytest.mark.parametrize("value,text", [(35_000, "35,000 جنيه"), (34_999, "34,999 جنيهًا"), (16_105, "16,105 جنيهات"), (5_001, "5,001 جنيه")])
def test_money_in_arabic(value, text):
    assert wording.money("ar", STORE.market, value) == text


# ---------- the checks on what a model writes in Arabic ----------


def arabic_desk(question="لابتوب بأقل من 40 ألف جنيه", **plan):
    item = Desk(STORE, question, [], TODAY)
    item.plan = Plan(**{"category": "laptop", "budget": 40_000} | plan)
    return item


def advise(item, headline, **args):
    rows = item.state(facts.price_points(item) + facts.spec_points(item))
    return advisor_tools(item)[0].invoke({"verdict": "buy", "headline": headline, "statement_ids": [rows[0]["id"]], "choice": "Pslim"} | args)


@pytest.mark.parametrize(
    "headline,problem",
    [
        ("The Lenovo IdeaPad Slim 3 suits you best.", "in Arabic"),
        ("سعر Lenovo IdeaPad Slim 3 هو 35 ألف جنيه.", "out of the headline"),
        ("سعر Lenovo IdeaPad Slim 3 هو ٣٥٬٠٠٠ جنيه.", "out of the headline"),
        ("جهاز Lenovo IdeaPad Slim 3 أسرع بنسبة 20 بالمئة.", "out of the headline"),
        ("جهاز Lenovo IdeaPad Slim 3 أفضل من X99.", "99"),
        ("هذا الجهاز ممتاز للدراسة.", "must name the product"),
    ],
)
def test_bad_arabic_headlines_are_refused(headline, problem):
    item = arabic_desk()
    assert problem in advise(item, headline) and item.advice is None


@pytest.mark.parametrize("headline", ["الأنسب لك هو Lenovo IdeaPad Slim 3.", "أفضل لابتوب بأقل من 40 ألف جنيه هو Lenovo IdeaPad Slim 3.", "ننصحك بشراء لينوفو IdeaPad Slim 3."])
def test_good_arabic_headlines_are_saved(headline):
    item = arabic_desk()
    assert advise(item, headline) == "Saved." and item.advice.headline == headline


def test_a_long_model_number_is_not_a_price():
    item = arabic_desk("Best laptop under 40,000 EGP")
    assert item.check_headline("Build it around the Intel Core i7-13700KF.", [], ["Intel Core i7-13700KF"]) == []
    assert item.check_headline("It costs 35,000.", [Point(text="35,000", source_ids=[])], [])


@pytest.mark.parametrize(
    "text,problem",
    [
        ("A leaker says the iPhone 20 may get a quad-curved display.", "in Arabic"),
        ("أكدت Apple أن iPhone 20 سيأتي بشاشة منحنية.", "report or a rumor"),
        ("سعر iPhone 20 سيكون 999 دولارًا حسب تسريب.", "999"),
    ],
)
def test_arabic_news_points_stay_with_their_article(text, problem):
    item = Desk(STORE, "أخبار الموبايلات", [], TODAY)
    item.plan = Plan(category="phone")
    first_lookup(item, "news_agent")
    submit = specialist_tools(item, "news_agent")[-1]
    assert problem in submit.invoke({"points": [{"text": text, "source_ids": ["Aleak"]}]})
    fine = {"text": "يقول تسريب إن iPhone 20 قد يأتي بشاشة منحنية من الجوانب الأربعة.", "source_ids": ["Aleak"]}
    assert submit.invoke({"points": [fine]}) == "Saved."


def test_units_may_be_arabic_words():
    told = "Samsung announces the Galaxy A58 with a 5,000mAh battery and 120Hz screen for $50"
    assert new_numbers("بطارية 5000 مللي أمبير وشاشة 120 هرتز في Galaxy A58 بسعر 50 دولارًا", told) == []
    assert new_numbers("بطارية 6000 مللي أمبير", told) == ["6000"]
    assert new_numbers("بطارية خمسة آلاف مللي أمبير", told) == []


@pytest.mark.parametrize("text,wrong", [("أعلنت سامسونج عن الهاتف رسميًا", True), ("من المتوقع أن تعلن سامسونج عن الهاتف", False), ("تسريب: سامسونج ستطلق الهاتف", False)])
def test_a_rumor_stays_a_rumor_in_arabic(text, wrong):
    assert overstates("Samsung reportedly plans a new phone", text) is wrong


def test_the_supervisor_may_use_arabic_names():
    item = Desk(STORE, "آيفون 17 كويس؟", [], TODAY)
    assert supervisor_tools(item)[0].invoke({"on_topic": True, "category": "phone", "products": ["آيفون 17"], "maker": "آبل", "agents": ["prices_agent"]}) == "Saved."
    assert item.plan.products == ["iPhone 17"] and item.focus()[0].id == "Pip17"
    off = Desk(STORE, "ما هي عاصمة فرنسا؟", [], TODAY)
    supervisor_tools(off)[0].invoke({"on_topic": False, "reply": "I only know electronics."})
    assert is_arabic(off.plan.reply)


@pytest.mark.parametrize("question,language", [("أفضل لابتوب بأقل من 40 ألف", "Arabic"), ("Best laptop under 40,000 EGP", "English")])
def test_the_agents_are_told_the_language(monkeypatch, question, language):
    from advisor import graph

    kept = {}

    def models(desk):
        kept["models"] = Models(main=Scripted(desk=desk, seen=[]), workers=[Scripted(desk=desk, seen=[])])
        return kept["models"]

    monkeypatch.setattr(graph, "demo_models", models)
    ask(question, STORE, today=TODAY)
    for model in (kept["models"].main, *kept["models"].workers):
        system, message = model.seen[0][0].content, json.loads(model.seen[0][-1].content)
        assert message["answer_in"] == language and message["question"] == question
        assert f"clear, simple {language}" in system


# ---------- on the page ----------


def test_latin_names_keep_their_direction():
    text = ui.sentence("التجميعة B3 (بمعالج Intel) فيها Core i5 مع Galaxy S26+ بسعر $549 فقط <b>", "ar")
    assert '(بمعالج <bdi dir="ltr">Intel</bdi>) فيها' in text
    assert '<bdi dir="ltr">Galaxy S26+</bdi>' in text and '<bdi dir="ltr">$549</bdi>' in text
    assert "<b>" not in text
    assert ui.sentence("Intel & AMD") == "Intel &amp; AMD"

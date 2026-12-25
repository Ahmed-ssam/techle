"""The Streamlit pages, run without a browser."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from shop import STORE
from streamlit import util
from streamlit.testing.v1 import AppTest

import advisor.data
import ui
from advisor.data import write_json
from advisor.trending import trending

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(monkeypatch, tmp_path):
    """The app on the fixed test data, without a key and without your real secrets."""
    write_json(tmp_path / "products.json", [item.model_dump(mode="json", exclude_none=True) for item in STORE.products])
    write_json(tmp_path / "articles.json", [item.model_dump(mode="json") for item in STORE.articles])
    write_json(tmp_path / "market.json", STORE.market.model_dump(mode="json"))
    (tmp_path / "graphics_cards.json").write_text((ROOT / "data" / "graphics_cards.json").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(advisor.data, "DATA_DIR", tmp_path)
    for name in ("GROQ_API_KEY", "MAIN_MODEL", "WORKER_MODELS"):
        monkeypatch.delenv(name, raising=False)
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    test.secrets = {"TESTING": "yes"}  # stands in for secrets.toml, so a test never uses your real key
    return test


def html(app):
    """The page itself, without the stylesheet and the list behind the bell."""
    return " ".join(item.value for item in app.get("html") if not item.value.startswith(("<style", '<ul class="short"')))


def open_page(app, name):
    """Go to a page by its address. switch_page() only knows pages that are files."""
    digest = getattr(util, "calc_hash", None) or util.calc_md5  # the name depends on the Streamlit version
    app._page_hash = digest(name)
    return app.run()


def ask(app, question, box="page"):
    app.text_input(key=f"question_{box}").set_value(question)
    return next(button for button in app.button if button.label == "Ask").click().run()


def test_news_opens_first_and_can_be_narrowed(app):
    app.run()
    assert not app.exception and "New in <em>Electronics</em>" in html(app)
    assert "iPhone 20 may get" in html(app) and "Trending Now" in html(app)
    app.button_group(key="section").set_value("headphones").run()
    assert not app.exception and "New in <em>Headphones</em>" in html(app)
    stories = html(app).split("Trending Now")[0]
    assert "JBL Tune 770NC" in stories and "iPhone 20 may" not in stories


def test_kinds_and_deals(app):
    app.run()
    app.button_group(key="kind").set_value("Reviews & Guides").run()
    stories = html(app).split("Trending Now")[0]
    assert not app.exception and "review" in stories.lower() and "iPhone 20 may" not in stories
    app.button_group(key="kind").set_value("Deals").run()
    assert not app.exception and "Deals in Egyptian stores" in html(app) and "% off" in html(app)


def test_the_more_menu_picks_a_kind_of_part(app):
    app.run()
    app.button_group(key="topic").set_value("gpu").run()
    assert not app.exception and "New in <em>Graphics cards</em>" in html(app)


def test_a_story_can_be_saved(app):
    app.run()
    assert "Saved stories (0)" in [link.label for link in app.get("page_link")]
    first = next(button for button in app.button if button.label == "Save this story")
    first.click().run()
    assert not app.exception and len(app.session_state["saved"]) == 1
    assert "Remove from saved stories" in [button.label for button in app.button]
    open_page(app, "saved")
    title = next(item.title for item in STORE.articles if item.id == app.session_state["saved"][0])
    assert not app.exception and ui.escape(title) in html(app)
    next(button for button in app.button if button.label == "Remove from saved stories").click().run()
    assert app.session_state["saved"] == [] and "Nothing saved yet" in app.info[0].value


def test_search_finds_stories_and_prices(app):
    app.query_params["q"] = "Galaxy A57"
    open_page(app, "search")
    assert not app.exception and "In the stores" in html(app) and "Galaxy A57" in html(app)
    app.query_params["q"] = "<b>zzz</b>"
    open_page(app, "search")
    assert not app.exception and "Nothing found" in app.info[0].value and "<b>zzz" not in html(app)


def test_reviews_and_comparisons(app):
    open_page(app, "reviews")
    assert not app.exception and "iPhone 17 review" in html(app) and "iPhone 20 may" not in html(app)
    open_page(app, "comparisons")
    assert not app.exception and "Lowest price" in html(app)
    app.multiselect[0].set_value(app.multiselect[0].value[:1]).run()
    assert not app.exception and "at least two" in app.info[0].value


def test_questions_get_answers(app):
    open_page(app, "ask")
    assert "Demo mode" in app.info[0].value
    app.button(key="example_0").click().run()
    assert not app.exception
    assert app.session_state["turns"][0]["answer"].advice.product_id == "Pslim"
    assert "Buy it" in html(app) and "EGP 35,000" in html(app)
    ask(app, "and for gaming under 70,000?")
    assert not app.exception and app.session_state["turns"][1]["answer"].advice.product_id == "Ptuf"
    next(button for button in app.button if button.label == "Start over").click().run()
    assert app.session_state["turns"] == []


def test_a_build_and_an_off_topic_question(app):
    open_page(app, "ask")
    ask(app, "Build me a gaming PC for 70,000")
    assert not app.exception and "Build this" in html(app) and "Total" in html(app)
    ask(app, "What is the capital of France?")
    assert not app.exception and "I can help with electronics" in html(app)


def test_an_arabic_question_is_answered_in_arabic(app):
    open_page(app, "ask")
    ask(app, "جمعلي كمبيوتر للألعاب بـ 70 ألف جنيه")
    page = html(app)
    assert not app.exception and "اجمع هذا الجهاز" in page and "الإجمالي" in page and "66,900 جنيه" in page
    assert "Total" not in page and "Build this" not in page
    assert any("ما وجده كل وكيل" in box.label for box in app.expander)
    ask(app, "Best laptop under 40,000 EGP")
    assert not app.exception and "Buy it" in html(app) and "اجمع هذا الجهاز" in html(app)  # each answer keeps its own language


def test_a_question_sent_from_the_news_page(app):
    app.session_state["pending"] = "What is new in phones this week?"
    open_page(app, "ask")
    assert not app.exception and "In short" in html(app)
    assert "news_agent" in app.session_state["turns"][0]["answer"].findings


def test_over_the_limit_the_rules_answer(app, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "not-a-real-key")  # never sent: over the limit no model is called
    app.session_state["asked"] = 99
    open_page(app, "ask")
    ask(app, "Best laptop under 40,000")
    assert not app.exception and app.session_state["turns"][0]["answer"].advice.reasons
    assert any("fixed rules" in caption.value for caption in app.caption)


def test_prices_can_be_searched_and_sorted(app):
    open_page(app, "prices")
    assert not app.exception and "4 Phones from <em>EGP 9,000</em>" in html(app)
    app.text_input(key="price_name").set_value("galaxy").run()
    assert "Galaxy A57" in html(app) and "iPhone" not in html(app)
    app.selectbox(key="price_order").set_value("Highest price").run()
    assert html(app).index("Galaxy A57") < html(app).index("Galaxy A18")
    app.text_input(key="price_name").set_value("nothing like this").run()
    assert not app.exception and "No product matches" in app.info[0].value


def test_the_builder_page(app):
    open_page(app, "builder")
    assert not app.exception and "RTX 5060" in html(app) and "Ready-made at this price" in html(app)
    app.number_input(key="budget").set_value(10_000).run()
    assert not app.exception and "No complete set" in app.info[0].value


def test_an_empty_hub_says_how_to_fill_it(app, tmp_path):
    for name in ("products.json", "articles.json"):
        (tmp_path / name).write_text("[]", encoding="utf-8")
    app.run()
    assert not app.exception and "scraper.news" in app.info[0].value
    open_page(app, "prices")
    assert not app.exception and "scraper.stores" in app.info[0].value


def test_text_from_outside_cannot_add_markup():
    assert "<script" not in ui.link("https://x.test/?a=<script>", "<script>alert(1)</script>")
    assert "href" not in ui.link("javascript:alert(1)", "click")
    story = STORE.articles[0].model_copy(update={"title": "<img src=x onerror=alert(1)>", "source": "<b>x</b>"})
    now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
    for page in (ui.story_html(story, now), ui.trending_html([(story, 2)]), ui.short_list_html([story], now)):
        assert "<img src=x" not in page and "<b>x" not in page
    assert "<img" not in ui.story_html(story.model_copy(update={"image": "javascript:alert(1)"}), now)
    odd = STORE.products[0].model_copy(update={"name": "<script>x</script>", "store": "<i>s</i>", "category": "mouse"})
    page = ui.products_html([odd], STORE.market)
    assert "<script" not in page and "<i>s" not in page


def test_the_robot_can_be_tickled(app):
    from views import common

    for piece in ("Let’s Start Techling", "😂", "🪶", "<i>Krr</i> <i>krr</i> <i>krr</i>"):
        assert piece in common._BUBBLE
    assert len(app.run().get("bidi_component")) == 2  # the bubble, and what the browser keeps
    open_page(app, "prices")
    assert not app.exception and len(app.get("bidi_component")) == 1


def test_every_section_has_an_icon():
    from advisor.categories import GROUPS

    assert set(ui.ICONS) == set(ui.SHORT) == set(GROUPS)


@pytest.mark.parametrize(
    ("minutes", "text"),
    [(0, "Just now"), (12, "12 min ago"), (60, "1 hour ago"), (150, "2 hours ago"), (1440, "1 day ago"), (4400, "3 days ago")],
)
def test_the_age_of_a_story(minutes, text):
    now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
    assert ui.ago(STORE.articles[0].model_copy(update={"at": now - timedelta(minutes=minutes)}), now) == text


def test_a_story_without_a_clock_time_shows_the_day():
    now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
    ages = [ui.ago(STORE.articles[0].model_copy(update={"published": now.date() - timedelta(days=days)}), now) for days in (0, 1, 4)]
    assert ages == ["Today", "Yesterday", "4 days ago"]


def test_trending_is_what_several_sites_write_about():
    day = STORE.articles[0].published
    titles = [
        ("one", "Lenovo Legion 9000 leaks before CES"), ("two", "This is the Lenovo Legion 9000"), ("three", "Lenovo Legion 9000: first pictures"),
        ("one", "Sony shows a new speaker"), ("two", "Ten tips for a clean keyboard"), ("four", "Epson EcoTank 4950 arrives"),
        *[("five", f"Brand{number} Model{number} announced") for number in range(30)],
    ]
    stories = [STORE.articles[0].model_copy(update={"id": f"T{number}", "title": title, "source": source, "published": day}) for number, (source, title) in enumerate(titles)]
    found = trending(stories, day)
    assert found[0] == (stories[0], 3) and len(found) == 3
    assert not {"T1", "T2"} & {article.id for article, _ in found}  # one subject takes one place
    assert trending(stories, day + timedelta(days=30)) == []


def test_the_saved_data_is_usable():
    """The files the scraper wrote: enough of everything, and nothing that is clearly wrong."""
    store = advisor.data.load_store(ROOT / "data")
    from advisor.categories import CATEGORIES, GROUPS

    assert all(store.in_category(key) for key in CATEGORIES)
    assert all(any(group in article.groups for article in store.articles) for group in GROUPS)
    assert all(item.price > 0 and item.url.startswith("https://") for item in store.products)
    assert len({item.id for item in store.products}) == len(store.products)
    assert all(article.at and article.image.startswith("https://") for article in store.articles[:20])

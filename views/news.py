"""The first page: the newest stories, the box to ask the agents, and what several sites write about."""

import streamlit as st

import ui
from advisor.categories import CATEGORIES, categories_in
from advisor.data import Product, Store
from advisor.search import one_per_name
from advisor.trending import trending
from views import common

KINDS = {
    "Everything": None, "Launches": ("launch",), "Rumors & Leaks": ("leak",), "Reviews & Guides": ("review", "guide"), "Deals": None,
}
TOPICS = [key for key, item in CATEGORIES.items() if item.group == "pc"]
DEALS = 12


@st.cache_data(show_spinner=False, max_entries=2)
def _topics(stamp: tuple) -> dict[str, list[str]]:
    """The stories about each kind of PC part, for the More menu."""
    found: dict[str, list[str]] = {}
    for article in common.get_store().articles:
        for key in categories_in(f"{article.title} {article.excerpt}"):
            found.setdefault(key, []).append(article.id)
    return {key: found[key] for key in TOPICS if key in found}


def _pick_topic() -> None:
    st.session_state.section = "pc" if st.session_state.topic else "all"


def deals(store: Store, section: str, topic: str | None) -> list[Product]:
    """The biggest discounts, at most two from each kind of product unless one kind was chosen."""
    kinds = [topic] if topic else [key for key, item in CATEGORIES.items() if section in ("all", item.group)]
    found = []
    for key in kinds:
        reduced = sorted((item for item in one_per_name(store.in_category(key)) if item.discount_pct), key=lambda item: -item.discount_pct)
        found += reduced[: 2 if len(kinds) > 1 else DEALS]
    return sorted(found, key=lambda item: -item.discount_pct)[:DEALS]


def page() -> None:
    store = common.get_store()
    topics = _topics(common.data_stamp())
    state = st.session_state
    section = state.get("section") or "all"
    topic = state.get("topic")
    subject = CATEGORIES[topic].plural if topic else "Electronics" if section == "all" else ui.SHORT[section]

    with st.container(key="hero"):
        st.html(
            f'<div class="hero"><div class="eyebrow">Your daily tech digest</div><h1>New in <em>{ui.escape(subject)}</em></h1>'
            "<p>The latest news, launches, leaks, and reviews from the world of tech.</p></div>"
        )
        with st.container(key="hero_actions", horizontal=True, gap="small"):
            st.html(f'<a class="cta" href="#headlines">{ui.icon("newsmode")}Today’s News{ui.icon("arrow_forward")}</a>', width="content")
            st.page_link(state.pages["ask"], label="Ask TECHLE AI", icon=":material/auto_awesome:")
        common.tickle()

    with st.container(key="tabs", horizontal=True, gap="small", wrap=False):
        section = common.section_tabs("section")
        with st.container(key="more_on" if topic else "more_off", width="content"), st.popover("More", icon=":material/more_horiz:"):
            st.pills("PC parts in the news", list(topics), format_func=lambda key: CATEGORIES[key].plural, key="topic", on_change=_pick_topic)

    with st.container(key="kinds", horizontal=True, vertical_alignment="center", gap="small"):
        kind = st.pills("Kind", list(KINDS), default="Everything", required=True, key="kind", label_visibility="collapsed") or "Everything"
        if st.button(":material/event_available: Sum up this week :material/auto_awesome:", key="sum_up", help="The agents read the news and tell you what matters"):
            common.send(f"What is new in {CATEGORIES[topic].plural if topic else 'electronics' if section == 'all' else ui.SHORT[section]} this week?")

    left, right = st.columns([805, 610], gap="medium")
    with left:
        if kind == "Deals":
            show_deals(store, section, topic)
        else:
            stories = [
                article for article in common.newest_first(store.articles)
                if (section == "all" or section in article.groups) and (not topic or article.id in topics.get(topic, []))
                and (KINDS[kind] is None or article.kind in KINDS[kind])
            ]
            if not store.articles:
                st.info("No news yet. Run python -m scraper.news to collect it.")
            elif not stories:
                st.info("Nothing of this kind here lately. Choose “Everything” to see the other stories.")
            else:
                common.story_card(stories, "news", (section, topic, kind), {item.id for item in [stories[0], *common.new_stories(store)]})
    with right, st.container(key="side"):
        common.ask_elsewhere("news")
        popular = trending(common.newest_first(store.articles), common.today())
        if popular:
            st.html(ui.trending_html(popular))


def show_deals(store: Store, section: str, topic: str | None) -> None:
    found = deals(store, section, topic)
    st.html('<h2 class="bar" id="headlines">Deals in Egyptian stores</h2>')
    if not found:
        st.info("No discounts here today. Choose another section, or see all prices on the Prices page.")
        return
    st.html(ui.deals_html(found, store.market))
    st.caption("Discounts are against each store's own regular price.")

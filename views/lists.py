"""Pages without a place in the menu: search results and saved stories."""

import streamlit as st

import ui
from advisor.search import find
from views import common

PRODUCTS = 12


def search_page() -> None:
    store = common.get_store()
    text = (st.query_params.get("q") or "").strip()[:100]
    if not text:
        st.html(ui.heading("Search", "TECHLE", "Use the magnifier at the top to find stories and prices."))
        return
    st.html(ui.heading("Results for", f"“{text}”"))
    stories = common.stories_with(text, common.newest_first(store.articles))
    exact, variants = find(text, store)
    products = sorted(exact or variants, key=lambda item: item.price)
    if not stories and not products:
        st.info("Nothing found. Try the brand and the model only, such as “Galaxy S26”.")
        return
    left, right = st.columns([805, 610], gap="medium")
    with left:
        if stories:
            common.story_card(stories, "search", (text,), title="Stories")
        else:
            st.info("No story mentions this.")
    with right, st.container(key="side"):
        st.html('<h2 class="bar">In the stores</h2>')
        if products:
            st.html(ui.products_html(products[:PRODUCTS], store.market))
        else:
            st.info("No store that we read has this.")


def saved_page() -> None:
    store = common.get_store()
    st.html(ui.heading("Your Saved", "Stories", "They are kept in this browser only."))
    by_id = {article.id: article for article in store.articles}
    stories = [by_id[key] for key in st.session_state.saved if key in by_id]
    if not stories:
        st.info("Nothing saved yet. Press the bookmark next to a story to keep it here.")
        return
    with st.container(key="narrow_saved"), st.container(key="card_saved", gap=None):
        common.story_rows(stories, "saved")

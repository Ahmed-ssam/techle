"""Reviews and buying guides from the sites the hub reads."""

import streamlit as st

import ui
from views import common


def page() -> None:
    store = common.get_store()
    st.html(ui.heading("Reviews &", "Guides", "What the sites wrote after they tested the product, newest first."))
    with st.container(key="tabs", horizontal=True):
        section = common.section_tabs("review_section")
    stories = [
        article for article in common.newest_first(store.articles)
        if article.kind in ("review", "guide") and (section == "all" or section in article.groups)
    ]
    left, right = st.columns([805, 610], gap="medium")
    with left:
        if stories:
            common.story_card(stories, "reviews", (section,), title="Latest Reviews")
        else:
            st.info("No review in this section lately. Choose “All” to see the others.")
    with right, st.container(key="side"):
        common.ask_elsewhere("reviews")

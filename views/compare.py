"""Two to four products side by side."""

import streamlit as st

import ui
from advisor.categories import CATEGORIES
from advisor.search import one_per_name, reviews_of, shortlist
from advisor.specs import display_name
from views import common

MOST = 4


def page() -> None:
    store = common.get_store()
    st.html(ui.heading("Compare", "Side by Side", "Pick up to four products and see their prices, specs and reviews next to each other."))
    kinds = [key for key in CATEGORIES if len(one_per_name(store.in_category(key))) > 1]
    if not kinds:
        st.info("No prices yet. Run python -m scraper.stores to collect them.")
        return
    with st.container(key="filters"):
        left, right = st.columns([1, 3])
        category = left.selectbox("Product", kinds, format_func=lambda key: CATEGORIES[key].plural, key="compare_kind")
        pool = {item.id: item for item in sorted(one_per_name(store.in_category(category)), key=lambda item: display_name(item).lower())}
        start = [item.id for item in shortlist(store, category, common.today(), limit=2)] or list(pool)[:2]
        chosen = right.multiselect(
            "Compare", list(pool), default=start, max_selections=MOST, placeholder="Type a name", key=f"compare_{category}",
            format_func=lambda key: f"{display_name(pool[key])}, {store.market.money(pool[key].price)}",
        )
    items = [pool[key] for key in chosen]
    if len(items) < 2:
        st.info("Pick at least two products.")
        return
    st.html(ui.compare_html(items, {item.id: reviews_of(display_name(item), store, category) for item in items}, store.market))
    st.caption("Specs are read from the names the stores use. Open the product's page before you buy.")
    if st.button("Ask the agents which one to buy", key="ask_which", type="primary", icon=":material/auto_awesome:"):
        common.send(f"Which one should I buy: {' or '.join(display_name(item) for item in items)}?")

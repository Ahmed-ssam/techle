"""Every price the hub knows, by kind of product."""

import streamlit as st

import ui
from advisor.categories import CATEGORIES
from advisor.search import one_per_name, rank_of
from advisor.text import words
from advisor.wording import EN, nice_date
from views import common

PRODUCTS = 40


def page() -> None:
    store = common.get_store()
    money = store.market.money
    if not store.products:
        st.html(ui.heading("Store", "Prices"))
        st.info("No prices yet. Run python -m scraper.stores to collect them.")
        return
    title = st.empty()
    with st.container(key="filters"):
        first, second, third, fourth = st.columns([1.1, 1.4, 1, 1.1])
        kinds = [key for key in CATEGORIES if store.in_category(key)]
        category = first.selectbox("Product", kinds, format_func=lambda key: CATEGORIES[key].plural, key="price_kind")
        text = second.text_input("Search by name", placeholder="Galaxy S26, RTX 5070, Logitech", key="price_name")
        limit = third.number_input(f"Up to ({store.market.currency})", min_value=0, value=None, step=1000, placeholder="Any price", key="price_limit")
        orders = ["Lowest price", "Highest price", "Biggest discount"]
        order = fourth.selectbox("Sort by", [*orders, "Best specs for the price"] if category in ("laptop", "phone", "gpu") else orders, key="price_order")
        pool = one_per_name(store.in_category(category))
        names = sorted({item.store for item in pool})
        stores = st.pills("Stores", names, selection_mode="multi", label_visibility="collapsed", key="price_stores") if len(names) > 1 else []

    wanted = words(text or "")
    shown = [
        item for item in pool
        if all(word in item.name.lower() for word in wanted) and (not limit or item.price <= limit) and (not stores or item.store in stores)
    ]
    keys = {
        "Lowest price": lambda item: item.price,
        "Highest price": lambda item: -item.price,
        "Biggest discount": lambda item: -item.discount_pct,
        "Best specs for the price": lambda item: -rank_of(item, "", store.cards) / item.price,
    }
    shown.sort(key=keys[order])
    title.html(ui.heading(f"{len(pool)} {CATEGORIES[category].plural} from", money(min(item.price for item in pool))))
    if not shown:
        st.info("No product matches. Raise the price limit or search with fewer words.")
        return
    st.html(ui.products_html(shown[:PRODUCTS], store.market))
    more = f"Showing {PRODUCTS} of {len(shown)}. " if len(shown) > PRODUCTS else ""
    st.caption(f"{more}Read from the stores on {nice_date(EN, max(item.seen_on for item in pool))}. Discounts are against each store's own regular price.")

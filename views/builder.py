"""A PC from parts that are in stock and fit each other."""

from datetime import date

import streamlit as st

import ui
from advisor.builder import Build, builds_for
from advisor.specs import specs_of
from views import common

USES = {"Gaming": "gaming", "Office and study": "office", "Design and editing": "design", "AI on your PC": "ai"}


@st.cache_data(show_spinner="Checking which parts fit together", max_entries=200)
def _builds(stamp: tuple, day: date, budget: int, use: str) -> list[Build]:
    return builds_for(common.get_store(), day, budget, use)


def page() -> None:
    store = common.get_store()
    money = store.market.money
    st.html(ui.heading("Build a PC from", "Parts in Stock", "Set a budget. The parts below fit each other: socket, memory type, case size and power are checked."))
    with st.container(key="filters"):
        left, right = st.columns([1, 2.4], vertical_alignment="bottom")
        budget = left.number_input(f"Budget ({store.market.currency})", min_value=10_000, max_value=500_000, value=60_000, step=5_000, key="budget")
        use = right.pills("Use", list(USES), default="Gaming", required=True, key="use") or "Gaming"
    builds = _builds(common.data_stamp(), common.today(), int(budget), USES[use])
    if not builds:
        st.info(f"No complete set of new parts fits {money(budget)} today. Raise the budget, or look at ready-made PCs on the Prices page.")
        return
    left, right = st.columns([805, 610], gap="medium")
    with left:
        titles = {build.title: build for build in builds}
        chosen = st.pills("Build", list(titles), default=builds[0].title, required=True, label_visibility="collapsed") if len(builds) > 1 else None
        build = titles.get(chosen, builds[0])
        if use != "Office and study" and build.part("gpu") is None:
            st.info("A new graphics card does not fit this budget. This PC uses the graphics inside the processor, and you can add a card later.")
        st.html(ui.build_html(build, store.market))
        rest = f" {money(budget - build.total)} of your budget is left." if budget > build.total else ""
        st.write(f"These parts draw about {build.watts} W by our estimate.{rest}")
    with right, st.container(key="side"):
        common.ask_elsewhere("builder")
        st.html(ui.notes_html([
            "Prices are for each part on its own. Some stores ask less for a graphics card when you buy the whole PC from them.",
            "Before you order, check on the store pages that the graphics card and the cooler fit inside the case.",
        ]))
        ready = sorted(
            (item for item in store.in_category("desktop") if 0.7 * budget <= item.price <= budget and (use != "Gaming" or specs_of("desktop", item.name).values["chip"])),
            key=lambda item: -item.price,
        )
        if ready:
            st.html('<h2 class="bar">Ready-made at this price</h2>')
            st.html(ui.products_html(ready[:3], store.market))

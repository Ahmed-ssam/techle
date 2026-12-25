"""TECHLE: electronics news, store prices in Egypt, a PC builder, and a team of agents to ask."""

import os
from pathlib import Path

import streamlit as st

import ui
from views import ask, builder, common, compare, lists, news, prices, reviews

TITLE = "TECHLE"
SETTINGS = ("GROQ_API_KEY", "MAIN_MODEL", "WORKER_MODELS")
ROOT = Path(__file__).parent
MENU = {
    "news": (news.page, "News", "newsmode"),
    "ask": (ask.page, "Ask the Agents", "auto_awesome"),
    "prices": (prices.page, "Prices", "sell"),
    "builder": (builder.page, "PC Builder", "desktop_windows"),
    "reviews": (reviews.page, "Reviews", "star"),
    "comparisons": (compare.page, "Comparisons", "sync_alt"),
}


def load_secrets() -> None:
    """Streamlit keeps secrets apart from the environment, the models read the environment."""
    try:
        for name in SETTINGS:
            if name in st.secrets and not os.environ.get(name):
                os.environ[name] = str(st.secrets[name])
    except FileNotFoundError:
        pass  # no secrets file: environment variables or demo mode


def header(current: str) -> None:
    """The logo, the menu, and the search, news and profile buttons."""
    pages = st.session_state.pages
    with st.container(key="topbar", horizontal=True, vertical_alignment="center", gap=None):
        with st.container(key="brand", width="content"):
            st.page_link(pages["news"], label=TITLE)
        with st.container(key="menu", horizontal=True, gap=None, wrap=False):
            for name, (_, title, icon) in MENU.items():
                with st.container(key=f"menu_{'on' if title == current else 'off'}_{name}", width="content"):
                    st.page_link(pages[name], label=title, icon=f":material/{icon}:")
        with st.container(key="tools", horizontal=True, width="content", vertical_alignment="center", gap=None, wrap=False):
            search_button()
            bell_button()
            profile_button()


def search_button() -> None:
    with st.container(key="tool_search", width="content"), st.popover("Search", icon=":material/search:"):
        with st.form("search", border=False, clear_on_submit=True):
            text = st.text_input("Search news and prices", placeholder="Galaxy S26", max_chars=100, key="search_text")
            if st.form_submit_button("Search", type="primary", width="stretch") and text.strip():
                common.go("search", q=text.strip())


def bell_button() -> None:
    state = st.session_state
    new = common.new_stories(common.get_store())
    unread = bool(new) and not state.bell_read
    with st.container(key="tool_bell_new" if unread else "tool_bell", width="content"):
        bell = st.popover("Notifications", icon=":material/notifications:", key="bell", on_change="rerun")
        with bell:
            st.markdown("**New since your last visit**" if state.last_visit else "**The newest story**")
            if new:
                st.html(ui.short_list_html(new[:6], ui.now_utc()))
                if len(new) > 6:
                    st.caption(f"And {len(new) - 6} more on the News page.")
            else:
                st.caption("Nothing new yet. The hub collects news several times a day.")
        if bell.open:
            state.bell_read = True


def profile_button() -> None:
    state = st.session_state
    with st.container(key="tool_profile", width="content"), st.popover("Your TECHLE", icon=":material/person:"):
        st.markdown("**Your TECHLE**")
        count = len(state.saved)
        st.page_link(state.pages["saved"], label=f"Saved stories ({count})", icon=":material/bookmark:")
        left = ask.questions_left()
        st.caption(
            f"The agents answer {left} more question{'' if left == 1 else 's'} in this visit." if common.has_key()
            else "Demo mode: fixed rules answer until a Groq key is added."
        )
        st.caption("There are no accounts. Saved stories stay in this browser.")


st.set_page_config(page_title=TITLE, page_icon=str(ROOT / "static" / "icon.png"), layout="wide", initial_sidebar_state="collapsed")
load_secrets()
st.html(ROOT / "assets" / "style.css")
for name, start in {"turns": [], "asked": 0, "saved": [], "kept_read": False, "last_visit": None, "bell_read": False, "topic": None}.items():
    st.session_state.setdefault(name, start)
# A function called "page" exists in every module, so each address is written out.
st.session_state.pages = {
    name: st.Page(run, title=title, icon=f":material/{icon}:", url_path="" if name == "news" else name, default=name == "news")
    for name, (run, title, icon) in MENU.items()
} | {
    "search": st.Page(lists.search_page, title="Search", url_path="search", visibility="hidden"),
    "saved": st.Page(lists.saved_page, title="Saved stories", url_path="saved", visibility="hidden"),
}
common.keep_in_browser()
page = st.navigation(list(st.session_state.pages.values()), position="hidden")
header(page.title)
page.run()

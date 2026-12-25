"""What the pages share: the data, what a visitor keeps, story rows and the box to ask the agents."""

import os
from datetime import date, datetime, timedelta
from pathlib import Path

import streamlit as st

import ui
from advisor import data
from advisor.data import Article, Store, load_store
from advisor.text import words

ROOT = Path(__file__).resolve().parent.parent
FIRST_STORIES = 8
MORE_STORIES = 10
MAX_SAVED = 200


def today() -> date:
    return ui.now_utc().date()


def has_key() -> bool:
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


def data_stamp() -> tuple:
    """Changes when the scraper updates a file, so cached answers are dropped."""
    return tuple(sorted((path.name, path.stat().st_mtime_ns) for path in Path(data.DATA_DIR).glob("*.json")))


@st.cache_resource(show_spinner=False, max_entries=1)
def _cached_store(stamp: tuple, version: int) -> Store:
    """Shared by all visitors. Nothing changes a store after it is loaded."""
    return load_store(data.DATA_DIR)


def get_store() -> Store:
    # After an update of the code the classes are new ones, and a store made of the old ones no longer fits them.
    return _cached_store(data_stamp(), id(Store))


def newest_first(articles: list[Article]) -> list[Article]:
    return sorted(articles, key=lambda item: (item.published, item.at.isoformat() if item.at else ""), reverse=True)


def go(name: str, **query) -> None:
    st.switch_page(st.session_state.pages[name], query_params=query or None)


# ---------- what a visitor keeps ----------

# There are no accounts. Saved stories and the time of the last visit stay in the visitor's own browser.
_KEEPER = """
export default function ({ data, setStateValue }) {
  const key = "techle";
  try {
    const kept = JSON.parse(localStorage.getItem(key) || "{}");
    if (data.saved) {
      localStorage.setItem(key, JSON.stringify({ ...kept, saved: data.saved }));
    } else {
      setStateValue("kept", { saved: kept.saved || [], visit: kept.visit || "", read: true });
      localStorage.setItem(key, JSON.stringify({ ...kept, visit: new Date().toISOString() }));
    }
  } catch {
    if (!data.saved) setStateValue("kept", { saved: [], visit: "", read: true });
  }
}
"""


def keep_in_browser() -> None:
    """Read once what this browser kept, then write the saved stories back whenever they change."""
    state = st.session_state
    keeper = st.components.v2.component("techle_keeper", js=_KEEPER)
    with st.container(key="keeper"):
        result = keeper(key="kept_here", data={"saved": state.saved if state.kept_read else None}, on_kept_change=lambda: None)
    kept = getattr(result, "kept", None)
    if state.kept_read or not isinstance(kept, dict) or not kept.get("read"):
        return
    state.kept_read = True
    known = {article.id for article in get_store().articles}
    old = [item for item in kept.get("saved") or [] if isinstance(item, str) and item in known]
    state.saved = list(dict.fromkeys([*state.saved, *old]))[:MAX_SAVED]
    try:
        state.last_visit = datetime.fromisoformat(str(kept.get("visit")).replace("Z", "+00:00"))
    except ValueError:
        state.last_visit = None


def toggle_saved(key: str) -> None:
    saved = st.session_state.saved
    st.session_state.saved = [item for item in saved if item != key] if key in saved else [key, *saved][:MAX_SAVED]


def new_stories(store: Store) -> list[Article]:
    """What came out since the last visit. On a first visit it is the newest story."""
    ordered = newest_first(store.articles)
    since = st.session_state.last_visit
    if since is None or since.tzinfo is None:
        return ordered[:1]
    return [article for article in ordered if article.at and article.at > since]


# ---------- pieces of a page ----------

SLOGAN = "Let’s Start Techling"
_BUBBLE = f"""<button type="button" title="Press to tickle the robot. It makes a sound.">
{SLOGAN} <span class="emoji laugh" aria-hidden="true">😂</span><span class="emoji feather" aria-hidden="true">🪶</span>
<span class="krr"><i>Krr</i> <i>krr</i> <i>krr</i></span></button>"""


def tickle() -> None:
    """What the robot says at the top of the first page. A press makes it giggle, in the browser only."""
    look, act = ((ROOT / "assets" / name).read_text(encoding="utf-8") for name in ("tickle.css", "tickle.js"))
    bubble = st.components.v2.component("techle_tickle", html=_BUBBLE, css=look, js=act)
    with st.container(key="tickle", width="content"):
        bubble(key="tickle_here", width="content", height="content")


def section_tabs(key: str) -> str:
    """The sections as tabs with an icon above each name."""
    icons = {"all": "grid_view", **ui.ICONS}
    names = {"all": "All", **ui.SHORT}
    return st.pills(
        "Section", list(names), format_func=lambda name: f":material/{icons[name]}: {names[name]}", key=key, default="all",
        required=True, label_visibility="collapsed", on_change=forget_topic,
    ) or "all"


def forget_topic() -> None:
    st.session_state.topic = None


def story_rows(stories: list[Article], place: str, new: set[str] = frozenset()) -> None:
    """One row for each story, with a button that saves it."""
    now = ui.now_utc()
    for article in stories:
        kept = article.id in st.session_state.saved
        with st.container(key=f"story_{place}_{article.id}", horizontal=True, vertical_alignment="center", gap="small", wrap=False):
            st.html(ui.story_html(article, now, article.id in new))
            st.button(
                "Remove from saved stories" if kept else "Save this story", key=f"save_{place}_{article.id}",
                icon=":material/bookmark_added:" if kept else ":material/bookmark:", on_click=toggle_saved, args=(article.id,),
                type="primary" if kept else "secondary",
            )


def story_card(stories: list[Article], place: str, filters: tuple, new: set[str] = frozenset(), title: str = "") -> None:
    """The stories in a card, today's apart from the earlier ones, with a button for more."""
    counts = st.session_state.setdefault("story_counts", {})
    count = counts.get((place, filters), FIRST_STORIES)
    shown = stories[:count]
    now = ui.now_utc()
    fresh = [item for item in shown if (now - item.at < timedelta(hours=24) if item.at else item.published >= now.date())]
    older = [item for item in shown if item not in fresh]
    with st.container(key=f"stories_{place}"):
        for name, items in ((title or "Today’s Headlines", fresh), ((title or "Latest Headlines") if not fresh else "Earlier", older)):
            if items:
                st.html(f'<h2 class="bar" id="{"headlines" if items is shown[:len(items)] or items[0] is shown[0] else "earlier"}">{ui.escape(name)}</h2>')
                with st.container(key=f"card_{place}_{'new' if items is fresh else 'old'}", gap=None):
                    story_rows(items, place, new)
        if len(stories) > count and st.button("Show more stories", key=f"more_{place}", icon=":material/expand_more:"):
            counts[(place, filters)] = count + MORE_STORIES
            st.rerun()


def ask_box(place: str, title: str = "Ask the Agents", text: str = "Get answers, summaries, comparisons, and buying recommendations.") -> str:
    """The purple panel with the robot. Returns the question that was just sent."""
    with st.container(key=f"askbox_{place}"):
        st.html(
            f'<div class="askhead"><h2>{ui.icon("auto_awesome")}{ui.escape(title)}</h2><p>{ui.escape(text)}</p>'
            '<img src="app/static/robot.webp" alt=""></div>'
        )
        with st.form(f"ask_{place}", border=False, clear_on_submit=True):
            with st.container(horizontal=True, vertical_alignment="center", gap="small", wrap=False):
                question = st.text_input(
                    "Your question", placeholder="e.g., Should I buy the Galaxy S26 or iPhone 17?", max_chars=400,
                    icon=":material/search:", label_visibility="collapsed", key=f"question_{place}",
                )
                sent = st.form_submit_button("Ask", icon=":material/send:")
    return question.strip() if sent and question else ""


def ask_elsewhere(place: str) -> None:
    """The same panel on a page without answers: it opens the page that has them."""
    question = ask_box(place)
    if question:
        send(question)


def send(question: str) -> None:
    st.session_state.pending = question
    go("ask")


def stories_with(text: str, articles: list[Article]) -> list[Article]:
    wanted = words(text)
    return [item for item in articles if wanted and all(word in f"{item.title} {item.excerpt} {item.source}".lower() for word in wanted)]

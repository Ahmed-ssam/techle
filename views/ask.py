"""Questions to the agents and their answers."""

from __future__ import annotations

from typing import TYPE_CHECKING

import streamlit as st

import ui
from advisor.data import Product, Store
from advisor.specs import display_name, specs_of
from views import common

if TYPE_CHECKING:
    from advisor.graph import Answer

EXAMPLES = (
    "Best laptop under 40,000 EGP for university",
    "I found an iPhone 17 256GB for 85,000 EGP. Is that a good price?",
    "Wireless headphones with noise cancelling under 6,000 EGP",
    "Build me a gaming PC for 60,000 EGP",
    "What is new in phones this week?",
)
AGENTS = {
    "supervisor": ("Supervisor", "understood the question and picked the team"),
    "news_agent": ("News agent", "read the latest news"),
    "timing_agent": ("Timing agent", "checked if now is a good moment"),
    "reviews_agent": ("Reviews agent", "looked for reviews"),
    "prices_agent": ("Prices agent", "compared store prices"),
    "specs_agent": ("Specs agent", "compared the specs"),
    "deals_agent": ("Deals agent", "looked for discounts"),
    "builder_agent": ("PC builder agent", "put the parts together"),
    "advisor": ("Advisor", "wrote the answer"),
}
QUESTIONS_PER_VISIT = 15
QUESTIONS_PER_DAY = 30  # for all visitors together. A free key allows 100 requests a day per model, a question takes 2 or 3


@st.cache_resource
def saved_answers() -> dict:
    """Answers shared by all visitors, so a repeated question costs nothing."""
    return {}


@st.cache_resource
def daily_count() -> dict:
    return {}


def limit_reached() -> str:
    if st.session_state.asked >= QUESTIONS_PER_VISIT:
        return "You reached the number of agent questions for one visit, so fixed rules wrote this answer."
    if daily_count().get(common.today(), 0) >= QUESTIONS_PER_DAY:
        return "Today's agent questions are used up, so fixed rules wrote this answer."
    return ""


def questions_left() -> int:
    """How many questions the agents still answer in this visit."""
    return max(0, min(QUESTIONS_PER_VISIT - st.session_state.asked, QUESTIONS_PER_DAY - daily_count().get(common.today(), 0)))


def answer_question(question: str, store: Store) -> Answer | None:
    """Run the agents and show each one as it finishes. Over the limit the rules answer instead."""
    today = common.today()
    history = [turn["question"] for turn in st.session_state.turns][-3:]
    real = common.has_key() and not limit_reached()
    cache_key = (question, tuple(history), real, today, common.data_stamp())
    answers = saved_answers()
    if cache_key in answers:
        return answers[cache_key]
    answer = None
    with st.status("The agents are working on it", expanded=True) as status:
        # The agent libraries take seconds to load, so the page does not wait for them.
        import groq

        from advisor.graph import Answer, stream
        from advisor.models import groq_models

        try:
            for step in stream(question, store, groq_models() if real else None, history, today):
                if isinstance(step, Answer):
                    answer = step
                    continue
                name, done = AGENTS[step["agent"]]
                st.write(f"{name} did not finish, so fixed rules did its part" if step["problem"] else f"{name} {done}")
        except (groq.AuthenticationError, groq.PermissionDeniedError):
            status.update(label="Groq refused the key", state="error")
            st.error("GROQ_API_KEY is wrong or may not use this model. Correct it in the app's Secrets, then ask again.")
            return None
        status.update(label="Done", state="complete", expanded=False)

    if real:
        st.session_state.asked += 1
        daily_count()[today] = daily_count().get(today, 0) + 1
    if not any(entry["problem"] for entry in answer.log):
        if len(answers) > 500:
            answers.clear()
        answers[cache_key] = answer
    return answer


def comparison(rows: list[Product], store: Store) -> list[dict]:
    table = []
    for item in rows:
        row = {"Product": display_name(item), f"Price ({store.market.currency})": round(item.price), "Store": item.store}
        for label, value in specs_of(item.category, item.name).shown:
            row[label] = f"{row[label]}, {value}" if label in row else value
        table.append(row | {"Page": item.url})
    return table


def show_answer(answer: Answer, store: Store, number: int) -> None:
    if not answer.plan.on_topic:
        st.html(f'<div class="headline">{ui.escape(answer.plan.reply)}</div>')
        return
    advice = answer.advice
    st.html(ui.answer_html(answer, store.product(advice.product_id), store.market))
    if advice.by_rules:
        st.caption("The advisor did not finish, so fixed rules wrote this answer.")

    rows = [store.product(key) for key in (advice.product_id, *advice.alternative_ids) if key]
    if len(rows) > 1:
        with st.expander("Compare with the alternatives"):
            st.dataframe(comparison(rows, store), hide_index=True, key=f"compare_{number}", column_config={"Page": st.column_config.LinkColumn(display_text="Open")})
    others = [build for build in answer.builds if build.id != advice.build_id]
    if advice.build_id and others:
        with st.expander("Other builds"):
            for build in others:
                st.markdown(f"**{build.title}**")
                st.html(ui.build_html(build, store.market))
    found = {name: finding.points for name, finding in answer.findings.items() if finding.points}
    if found:
        with st.expander(f"What each agent found ({len(found)} on this question)"):
            for name, points in found.items():
                st.markdown(f"**{AGENTS[name][0]}**")
                st.html(ui.points_html(points, answer.sources))


def show_question(question: str):
    st.chat_message("user", avatar=":material/person:").write(question.replace("$", r"\$"))
    return st.chat_message("assistant", avatar=":material/auto_awesome:")


def page() -> None:
    store = common.get_store()
    state = st.session_state
    with st.container(key="narrow_ask"):
        stores = len({item.store for item in store.products})
        question = common.ask_box(
            "page", text=f"What to buy, whether a price is fair, or what is new. A team of nine agents reads the news and the prices of {stores} Egyptian stores."
        )
        question = question or state.pop("pending", None)
        examples = st.empty()
        if not state.turns and not question:
            with examples.container(horizontal=True, key="examples", gap="small"):
                for number, example in enumerate(EXAMPLES):
                    if st.button(example, key=f"example_{number}"):
                        question = example
        if question:
            examples.empty()  # makes room for the agents' progress
        if not common.has_key():
            st.info("Demo mode: the news and prices are real, and fixed rules write the answers. Add GROQ_API_KEY to switch the agents on.")

        newest = st.container()
        for number, turn in reversed(list(enumerate(state.turns))):
            with show_question(turn["question"]):
                show_answer(turn["answer"], store, number)
                if turn["note"]:
                    st.caption(turn["note"])
        if state.turns and st.button("Start over", key="start_over", icon=":material/restart_alt:"):
            state.turns = []
            st.rerun()

        if question:
            with newest, show_question(question):
                note = limit_reached() if common.has_key() else ""
                answer = answer_question(question, store)
            if answer is not None:
                state.turns.append({"question": question, "answer": answer, "note": note})
                st.rerun()

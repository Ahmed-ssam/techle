"""Questions to the agents and their answers."""

from __future__ import annotations

from typing import TYPE_CHECKING

import streamlit as st

import ui
from advisor.data import Product, Store
from advisor.specs import display_name, specs_of
from advisor.wording import AR, agent_done, agent_name, build_title, currency, language_of, listed, say, spec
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
    """The sentence to show when the agents may not answer any more questions."""
    if st.session_state.asked >= QUESTIONS_PER_VISIT:
        return "visit_limit"
    if daily_count().get(common.today(), 0) >= QUESTIONS_PER_DAY:
        return "day_limit"
    return ""


def questions_left() -> int:
    """How many questions the agents still answer in this visit."""
    return max(0, min(QUESTIONS_PER_VISIT - st.session_state.asked, QUESTIONS_PER_DAY - daily_count().get(common.today(), 0)))


def answer_question(question: str, store: Store) -> Answer | None:
    """Run the agents and show each one as it finishes. Over the limit the rules answer instead."""
    today, language = common.today(), language_of(question)
    history = [turn["question"] for turn in st.session_state.turns][-3:]
    real = common.has_key() and not limit_reached()
    cache_key = (question, tuple(history), real, today, common.data_stamp())
    answers = saved_answers()
    if cache_key in answers:
        return answers[cache_key]
    answer = None
    with st.status(say(language, "working"), expanded=True) as status:
        # The agent libraries take seconds to load, so the page does not wait for them.
        import groq

        from advisor.graph import Answer, stream
        from advisor.models import groq_models

        try:
            for step in stream(question, store, groq_models() if real else None, history, today):
                if isinstance(step, Answer):
                    answer = step
                    continue
                name = step["agent"]
                st.write(say(language, "not_finished", name=agent_name(language, name)) if step["problem"] else agent_done(language, name))
        except (groq.AuthenticationError, groq.PermissionDeniedError):
            status.update(label="Groq refused the key", state="error")
            st.error("GROQ_API_KEY is wrong or may not use this model. Correct it in the app's Secrets, then ask again.")
            return None
        status.update(label=say(language, "done"), state="complete", expanded=False)

    if real:
        st.session_state.asked += 1
        daily_count()[today] = daily_count().get(today, 0) + 1
    if not any(entry["problem"] for entry in answer.log):
        if len(answers) > 500:
            answers.clear()
        answers[cache_key] = answer
    return answer


def comparison(rows: list[Product], store: Store, language: str) -> list[dict]:
    table = []
    for item in rows:
        price = say(language, "Price", currency=currency(language, store.market))
        row = {say(language, "Product"): display_name(item), price: round(item.price), say(language, "Store"): item.store}
        for label, value in specs_of(item.category, item.name).shown:
            label, value = say(language, label), spec(language, label, value)
            row[label] = listed(language, [row[label], value]) if label in row else value
        table.append(row | {say(language, "Page"): item.url})
    return table


def show_answer(answer: Answer, store: Store, number: int) -> None:
    if not answer.plan.on_topic:
        st.html(ui.headline_html(answer.plan.reply, answer.language))
        return
    advice, language = answer.advice, answer.language
    st.html(ui.answer_html(answer, store.product(advice.product_id), store.market))
    if advice.by_rules:
        st.caption(say(language, "by_rules"))

    rows = [store.product(key) for key in (advice.product_id, *advice.alternative_ids) if key]
    if len(rows) > 1:
        with st.expander(say(language, "alternatives")):
            page = {say(language, "Page"): st.column_config.LinkColumn(display_text=say(language, "Open"))}
            st.dataframe(comparison(rows, store, language), hide_index=True, key=f"compare_{number}", column_config=page)
    others = [build for build in answer.builds if build.id != advice.build_id]
    if advice.build_id and others:
        with st.expander(say(language, "other_builds")):
            for build in others:
                st.markdown(f"**{build_title(language, build.title)}**")
                st.html(ui.build_html(build, store.market, language))
    found = {name: finding.points for name, finding in answer.findings.items() if finding.points}
    if found:
        with st.expander(say(language, "each_agent", count=len(found))):
            for name, points in found.items():
                st.markdown(f"**{agent_name(language, name)}**")
                st.html(ui.points_html(points, answer.sources, language))


def turn_box(question: str, number: int | str):
    """The place of a question and its answer. An Arabic one is laid out from right to left."""
    return st.container(key=f"{'rtl' if language_of(question) == AR else 'ltr'}_{number}")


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
            with turn_box(turn["question"], number), show_question(turn["question"]):
                show_answer(turn["answer"], store, number)
                if turn["note"]:
                    st.caption(say(turn["answer"].language, turn["note"]))
        if state.turns and st.button("Start over", key="start_over", icon=":material/restart_alt:"):
            state.turns = []
            st.rerun()

        if question:
            with newest, turn_box(question, "new"), show_question(question):
                note = limit_reached() if common.has_key() else ""
                answer = answer_question(question, store)
            if answer is not None:
                state.turns.append({"question": question, "answer": answer, "note": note})
                st.rerun()

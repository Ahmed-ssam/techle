"""The language models: Groq for real answers, a scripted one for demo mode."""

import os
import uuid
from dataclasses import dataclass

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

from advisor import fallback
from advisor.desk import Desk

# Each Groq model has its own limits. The strong one plans and advises, and the
# specialists take turns on the other two.
MAIN_MODEL = "openai/gpt-oss-120b"
WORKER_MODELS = "openai/gpt-oss-20b, qwen/qwen3.8-27b"


@dataclass
class Models:
    main: BaseChatModel
    workers: list[BaseChatModel]


def has_key() -> bool:
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


def groq_models() -> Models:
    """The real models. Reads GROQ_API_KEY, MAIN_MODEL and WORKER_MODELS (separated by commas)."""
    if not has_key():
        raise ValueError("GROQ_API_KEY is missing.")
    from langchain_groq import ChatGroq

    # Groq counts max_tokens against the limit per minute before the answer is written, so it stays small.
    def model(name: str, retries: int, max_tokens: int) -> BaseChatModel:
        extra = {"reasoning_effort": "low"} if "gpt-oss" in name else {}
        return ChatGroq(model=name, temperature=0, max_tokens=max_tokens, max_retries=retries, timeout=60, **extra)

    workers = [name.strip() for name in (os.environ.get("WORKER_MODELS") or WORKER_MODELS).split(",") if name.strip()]
    return Models(
        main=model(os.environ.get("MAIN_MODEL") or MAIN_MODEL, retries=3, max_tokens=1500),
        # No waiting here: when one worker model is at its limit, the other takes over.
        workers=[model(name, retries=0, max_tokens=900) for name in workers],
    )


def demo_models(desk: Desk) -> Models:
    model = DemoModel(desk=desk)
    return Models(main=model, workers=[model])


class DemoModel(BaseChatModel):
    """Walks the real graph and submits through the real checks, with no provider behind it."""

    desk: Desk
    agent: str = ""
    tool_names: list[str] = Field(default_factory=list)

    model_config = {"arbitrary_types_allowed": True}

    @property
    def _llm_type(self) -> str:
        return "demo"

    def bind_tools(self, tools, **kwargs):
        return DemoModel(desk=self.desk, agent=self.agent, tool_names=[tool.name for tool in tools])

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        results = [message for message in messages if isinstance(message, ToolMessage)]
        if results and str(results[-1].content).startswith("ERROR"):
            reply = AIMessage(content=str(results[-1].content))
        else:
            name, args = self._next_call(messages)
            reply = AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": uuid.uuid4().hex}])
        return ChatResult(generations=[ChatGeneration(message=reply)])

    def _next_call(self, messages) -> tuple[str, dict]:
        desk, tools = self.desk, self.tool_names
        if "submit_plan" in tools:
            return "submit_plan", {key: value for key, value in fallback.guess_plan(desk).items() if value is not None}
        if "submit_advice" in tools:
            args = fallback.advice_args(desk)
            args = {key: value for key, value in args.items() if value is not None}
            return "submit_advice", args | {"statement_ids": self._ids(args.pop("reasons"))}
        agent = next(name for name in desk.plan.agents if f'"you": "{name}"' in str(messages))
        points = fallback.specialist_points(desk, agent)
        if agent in ("news_agent", "timing_agent", "reviews_agent"):
            return "submit_findings", {"points": [point.model_dump() for point in points[:3]]}
        return "submit_findings", {"statement_ids": self._ids(points)}

    def _ids(self, points) -> list[str]:
        return [row["id"] for row in self.desk.state(points)]

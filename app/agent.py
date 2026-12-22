import os

from dotenv import load_dotenv
from collections.abc import Callable

from google.adk import Context, Workflow
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import format_check, gate, intake, publish, reject


load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")


def build_workflow(model: BaseLlm | str, kb_search: Callable[[str], str] | None = None) -> Workflow:
    a = build_agents(model)
    reviews = JoinNode(name="reviews")

    def retrieve_context(ctx: Context, node_input):
        request = ctx.state.get("request", "")
        ctx.state["kb_context"] = kb_search(request) if kb_search else "NOT_FOUND"
        return node_input

    return Workflow(
        name="dockerfile_team",
        max_concurrency=2,
        edges=[
            ("START", intake),

            (intake, {
                "ok": retrieve_context,
                "reject": reject,
            }),

            (retrieve_context, a["dockerfile_writer"]),
            (a["dockerfile_writer"], format_check),

            (format_check, {
                "ok": (
                    a["security_reviewer"],
                    a["size_optimizer"],
                ),
                "fix": a["dockerfile_writer"],
                "publish": publish,
            }),

            (a["security_reviewer"], reviews),
            (a["size_optimizer"], reviews),

            (reviews, a["devops_lead"], gate),

            (gate, {
                "revise": a["dockerfile_writer"],
                "publish": publish,
            }),
        ],
    )


def gemini() -> Gemini:
    return Gemini(
        model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
        retry_options=types.HttpRetryOptions(attempts=2),
    )

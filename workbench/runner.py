import asyncio
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

from google.adk import Workflow
from google.adk.runners import InMemoryRunner
from google.genai import types


OnEvent = Callable[[dict], None]


@dataclass
class RunResult:
    state: dict
    trace: list[dict]
    final_text: str
    tool_outputs: list[str] = field(default_factory=list)
    llm_calls: dict[str, int] = field(default_factory=dict)
    tokens: int = 0
    seconds: float = 0.0


async def run_agent_async(agent, text: str, on_event: OnEvent | None = None) -> RunResult:
    app_name = "workbench"
    user_id = "devops"
    runner = InMemoryRunner(agent=agent, app_name=app_name)
    session = await runner.session_service.create_session(app_name=app_name, user_id=user_id)
    trace, tool_outputs, calls = [], [], defaultdict(int)
    tokens, final_text = 0, ""
    started = time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=text)])
    async for event in runner.run_async(user_id=user_id, session_id=session.id, new_message=message):
        parts = event.content.parts if event.content and event.content.parts else []
        event_text = "".join(p.text or "" for p in parts)
        for part in parts:
            if part.function_response and part.function_response.response:
                response = part.function_response.response
                tool_outputs.append(str(response.get("result", response)))
        from_model = event.author != "user" and not (
            isinstance(agent, Workflow) and event.author == agent.name
        )
        model_parts = any(p.text or p.function_call for p in parts)
        if from_model and (event.usage_metadata or model_parts):
            calls[event.author] += 1
        if event.usage_metadata:
            tokens += event.usage_metadata.total_token_count or 0
        if event_text:
            final_text = event_text
        node = (event.node_info.path or "").split("/")[-1] if event.node_info else ""
        record = {
            "t": round(time.perf_counter() - started, 2),
            "author": event.author,
            "node": node,
            "route": event.actions.route if event.actions else None,
            "text": event_text[:300],
        }
        trace.append(record)
        if on_event:
            on_event(record)
    session = await runner.session_service.get_session(
        app_name=app_name, user_id=user_id, session_id=session.id
    )
    return RunResult(dict(session.state), trace, final_text, tool_outputs, dict(calls),
                     tokens, round(time.perf_counter() - started, 2))


def run_agent(agent, text: str, on_event: OnEvent | None = None) -> RunResult:
    return asyncio.run(run_agent_async(agent, text, on_event))

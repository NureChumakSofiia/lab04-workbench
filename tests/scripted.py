import json
from collections.abc import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field


class ScriptedLlm(BaseLlm):
    script: dict[str, list] = Field(default_factory=dict)
    calls: list[str] = Field(default_factory=list)

    async def generate_content_async(
        self,
        llm_request: LlmRequest,
        stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:

        instruction = str(
            llm_request.config.system_instruction or ""
        )

        for marker, replies in self.script.items():
            if marker in instruction:
                self.calls.append(marker)

                reply = (
                    replies.pop(0)
                    if len(replies) > 1
                    else replies[0]
                )

                text = json.dumps(reply, ensure_ascii=False)

                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[types.Part(text=text)]
                    )
                )
                return

        raise AssertionError("No scripted reply")


class ToolCallingLlm(BaseLlm):
    calls: list[tuple[str, dict]] = Field(default_factory=list)
    answer: str = ""
    seen_tool_results: list[str] = Field(default_factory=list)

    async def generate_content_async(self, llm_request, stream=False):
        last = llm_request.contents[-1].parts[0] if llm_request.contents else None
        if last is not None and last.function_response:
            self.seen_tool_results.append(str(last.function_response.response))
        if self.calls:
            name, args = self.calls.pop(0)
            part = types.Part(function_call=types.FunctionCall(name=name, args=args))
        else:
            part = types.Part(text=self.answer)
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


class DemoKbLlm(BaseLlm):
    async def generate_content_async(self, llm_request, stream=False):
        import re

        parts = llm_request.contents[-1].parts
        responses = [p.function_response.response for p in parts if p.function_response]
        if responses:
            response = str(responses[0].get("result", ""))
            match = re.search(
                r'<fragment source="(\[\[.*?\]\])"[^>]*>\s*(.*?)\s*</fragment>',
                response, re.DOTALL,
            )
            answer = (f"{match[2]}\n\n{match[1]}" if match else
                      "У демонстраційній базі не знайдено відповідного фрагмента.")
            part = types.Part(text=answer)
        else:
            query = " ".join(p.text or "" for p in parts)
            part = types.Part(function_call=types.FunctionCall(
                name="search_knowledge", args={"query": query}
            ))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))

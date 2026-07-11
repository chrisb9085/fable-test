"""LLM provider abstraction for the Budget Tracker.

Both Anthropic and OpenAI are supported. The active provider is chosen by
which API key is present in the environment:

  - ANTHROPIC_API_KEY  -> Anthropic Claude
  - OPENAI_API_KEY     -> OpenAI

If both are set, AI_PROVIDER=anthropic|openai picks one (Anthropic wins by
default). If neither is set, AI features are disabled and the rest of the
app works normally.

Tools are declared in the Anthropic-native shape
({name, description, input_schema}) and converted for OpenAI.
"""

import json
import os
from abc import ABC, abstractmethod
from typing import Callable, Optional

ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-8")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o")

MAX_TOOL_ROUNDS = 10

# executor(tool_name, tool_input_dict) -> result string
ToolExecutor = Callable[[str, dict], str]


class AIProvider(ABC):
    """A chat completion backend with optional tool use."""

    name: str = "none"

    @abstractmethod
    def complete(self, system: str, user_text: str) -> str:
        """Single-shot completion with no tools."""

    @abstractmethod
    def chat_with_tools(
        self,
        system: str,
        history: list[dict],
        tools: list[dict],
        executor: ToolExecutor,
    ) -> str:
        """Run a full agentic turn: call the model, execute any requested
        tools, feed results back, and return the final text answer.

        `history` is a provider-neutral list of {"role": "user"|"assistant",
        "content": str} dicts ending with the latest user message.
        """


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def __init__(self):
        import anthropic

        self._client = anthropic.Anthropic()
        self._model = ANTHROPIC_MODEL

    def complete(self, system: str, user_text: str) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=system,
            messages=[{"role": "user", "content": user_text}],
        )
        return self._text_of(response)

    def chat_with_tools(self, system, history, tools, executor) -> str:
        messages = [{"role": m["role"], "content": m["content"]} for m in history]
        response = self._create(system, messages, tools)

        rounds = 0
        while response.stop_reason == "tool_use" and rounds < MAX_TOOL_ROUNDS:
            rounds += 1
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": _safe_execute(executor, block.name, block.input),
                        }
                    )
            messages.append({"role": "user", "content": results})
            response = self._create(system, messages, tools)

        return self._text_of(response)

    def _create(self, system, messages, tools):
        return self._client.messages.create(
            model=self._model,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=system,
            messages=messages,
            tools=tools,
        )

    @staticmethod
    def _text_of(response) -> str:
        if response.stop_reason == "refusal":
            return "I can't help with that request."
        return "\n".join(b.text for b in response.content if b.type == "text").strip()


class OpenAIProvider(AIProvider):
    name = "openai"

    def __init__(self):
        import openai

        self._client = openai.OpenAI()
        self._model = OPENAI_MODEL

    def complete(self, system: str, user_text: str) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_text},
            ],
        )
        return (response.choices[0].message.content or "").strip()

    def chat_with_tools(self, system, history, tools, executor) -> str:
        messages = [{"role": "system", "content": system}]
        messages += [{"role": m["role"], "content": m["content"]} for m in history]
        openai_tools = [self._to_openai_tool(t) for t in tools]

        rounds = 0
        while True:
            response = self._client.chat.completions.create(
                model=self._model, messages=messages, tools=openai_tools
            )
            message = response.choices[0].message
            if not message.tool_calls or rounds >= MAX_TOOL_ROUNDS:
                return (message.content or "").strip()

            rounds += 1
            messages.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": c.id,
                            "type": "function",
                            "function": {
                                "name": c.function.name,
                                "arguments": c.function.arguments,
                            },
                        }
                        for c in message.tool_calls
                    ],
                }
            )
            for call in message.tool_calls:
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": _safe_execute(executor, call.function.name, args),
                    }
                )

    @staticmethod
    def _to_openai_tool(tool: dict) -> dict:
        return {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"],
            },
        }


def _safe_execute(executor: ToolExecutor, name: str, args: dict) -> str:
    try:
        return executor(name, args)
    except Exception as exc:  # surface tool failures to the model, don't crash
        return f"Error executing {name}: {exc}"


def get_provider() -> Optional[AIProvider]:
    """Pick a provider from the environment, or None if AI is unavailable."""
    has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_openai = bool(os.environ.get("OPENAI_API_KEY"))
    preference = os.environ.get("AI_PROVIDER", "").strip().lower()

    try:
        if preference == "openai" and has_openai:
            return OpenAIProvider()
        if preference == "anthropic" and has_anthropic:
            return AnthropicProvider()
        if has_anthropic:
            return AnthropicProvider()
        if has_openai:
            return OpenAIProvider()
    except ImportError:
        return None
    return None

"""
llm_factory.py
--------------
Configurable LLM provider factory supporting Google Gemini (default) and OpenAI
via environment variables, plus shared JSON fence-stripping and retry helpers.
"""

import json
import os
import re
from typing import Any, Optional

from dotenv import load_dotenv

load_dotenv()


def get_llm(temperature: float = 0.1, model_override: Optional[str] = None):
    """Returns a LangChain chat model based on LLM_PROVIDER env var."""
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

    if provider == "openai" and os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI

        model = model_override or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        return ChatOpenAI(
            model=model,
            temperature=temperature,
            api_key=os.getenv("OPENAI_API_KEY"),
        )

    from langchain_google_genai import ChatGoogleGenerativeAI

    model = model_override or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    return ChatGoogleGenerativeAI(
        model=model,
        temperature=temperature,
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )


class LazyLLM:
    """Defers LLM client instantiation until first use so app startup never fails on missing env vars."""

    def __init__(self, temperature: float = 0.1, model_override: Optional[str] = None):
        self._temperature = temperature
        self._model_override = model_override
        self._instance = None

    def _get(self):
        if self._instance is None:
            self._instance = get_llm(temperature=self._temperature, model_override=self._model_override)
        return self._instance

    def __getattr__(self, name: str):
        return getattr(self._get(), name)


def strip_code_fences(text: str) -> str:
    """Defensive cleanup in case an LLM wraps JSON output in markdown fences."""
    if not text:
        return ""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def invoke_json_with_retry(llm: Any, system_prompt: str, human_prompt: str) -> dict:
    """Invokes an LLM expecting JSON, retrying once with an explicit fix prompt on parse error."""
    messages = [
        ("system", system_prompt),
        ("human", human_prompt),
    ]
    response = llm.invoke(messages)
    raw_output = response.content if hasattr(response, "content") else str(response)
    cleaned = strip_code_fences(raw_output)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        retry_messages = messages + [
            ("assistant", raw_output),
            ("human", "That was not valid JSON. Return ONLY the corrected JSON object."),
        ]
        retry_response = llm.invoke(retry_messages)
        retry_raw = retry_response.content if hasattr(retry_response, "content") else str(retry_response)
        return json.loads(strip_code_fences(retry_raw))


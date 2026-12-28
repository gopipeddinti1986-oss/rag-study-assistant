"""Groq transport with bounded outputs and sanitized errors."""
import os
from functools import lru_cache

from groq import Groq

DEFAULT_MODEL = "openai/gpt-oss-20b"


class ProviderError(Exception):
    pass


@lru_cache(maxsize=1)
def client():
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise ProviderError()
    return Groq(api_key=key, timeout=30, max_retries=1)


def model_options():
    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL)
    options = {"model": model}
    if model.startswith("openai/gpt-oss-"):
        options["reasoning_effort"] = "low"
    return options


def completion(messages, stream):
    return client().chat.completions.create(
        **model_options(),
        messages=messages, temperature=0, max_completion_tokens=900, stream=stream)


def ask_llm(messages):
    try:
        return completion(messages, False).choices[0].message.content
    except Exception as exc:
        raise ProviderError() from exc


def stream_llm(messages):
    try:
        with completion(messages, True) as stream:
            for event in stream:
                if event.choices and event.choices[0].delta.content:
                    yield event.choices[0].delta.content
    except Exception as exc:
        raise ProviderError() from exc


def structured(messages):
    try:
        response = client().chat.completions.create(
            **model_options(),
            messages=messages, temperature=0.15, max_completion_tokens=4096,
            response_format={"type": "json_object"})
        return response.choices[0].message.content
    except Exception as exc:
        raise ProviderError() from exc

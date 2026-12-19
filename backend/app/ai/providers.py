"""One small interface over three AI services: Anthropic, OpenAI and Google Gemini.

Each adapter uses the vendor's own Python library and asks for JSON that follows a schema. The answer is checked
again here with Pydantic, because not every vendor enforces every rule. Failures come back as an AIError with a
short code; vendor error text is never passed on, since it can contain part of the key.
"""
from dataclasses import dataclass
import base64
from typing import Any, TypeVar

import anthropic
from google import genai
from google.genai import errors as genai_errors
import openai
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

TIMEOUT_SECONDS = 40.0  # one try only: when it fails, the built-in rules answer
MAX_OUTPUT_TOKENS = 16000  # includes the model's own thinking, so it must be far above the size of the answer


class AIError(Exception):
    """code: bad_key | no_access | no_model | busy | declined | cut_off | unreachable | bad_answer | failed"""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class Photo:
    media_type: str
    data: bytes

    @property
    def b64(self) -> str:
        return base64.b64encode(self.data).decode("ascii")


@dataclass
class RawReply:
    text: str
    input_tokens: int
    output_tokens: int


_KEEP = {"type", "description", "enum", "items", "properties", "required", "anyOf"}


def portable_schema(model: type[BaseModel]) -> dict[str, Any]:
    """A JSON schema that all three services accept: no references, every field required, no extra fields."""
    source = model.model_json_schema()
    defs = source.get("$defs", {})

    def walk(node: dict[str, Any]) -> dict[str, Any]:
        if "$ref" in node:
            node = {**defs[node["$ref"].rsplit("/", 1)[-1]], **{k: v for k, v in node.items() if k != "$ref"}}
        out: dict[str, Any] = {}
        for key, value in node.items():
            if key not in _KEEP:
                continue
            if key == "properties":
                out[key] = {name: walk(child) for name, child in value.items()}
            elif key == "items":
                out[key] = walk(value)
            elif key == "anyOf":
                out[key] = [walk(child) for child in value]
            else:
                out[key] = value
        if "const" in node:
            out["enum"] = [node["const"]]
        if out.get("type") == "object":
            out["required"] = list(out.get("properties", {}))
            out["additionalProperties"] = False
        return out

    return walk(source)


_NOT_CHAT = ("audio", "realtime", "live", "image", "tts", "transcribe", "embedding", "moderation", "instruct", "omni-moderation")


class AnthropicProvider:
    default_model = "claude-opus-5-5"
    # Models that can hand a declined request to another Claude model inside the same call
    _with_fallback = ("claude-opus-5", "claude-sonnet-5-5", "claude-fable-5")
    _with_effort = ("claude-opus-4-6", "claude-opus-4-7", "claude-opus-4-8", "claude-opus-5", "claude-sonnet-4-6", "claude-sonnet-5", "claude-haiku-5", "claude-fable-5")

    def __init__(self, api_key: str, base_url: str | None = None) -> None:
        self.client = anthropic.Anthropic(api_key=api_key, base_url=base_url, timeout=TIMEOUT_SECONDS, max_retries=0)

    def list_models(self) -> list[str]:
        return [m.id for m in self.client.models.list(limit=100)]

    def ask(self, *, model: str, system: str, text: str, schema: dict[str, Any], photo: Photo | None) -> RawReply:
        content: list[dict[str, Any]] = [{"type": "text", "text": text}]
        if photo:
            content.insert(0, {"type": "image", "source": {"type": "base64", "media_type": photo.media_type, "data": photo.b64}})
        output_config: dict[str, Any] = {"format": {"type": "json_schema", "schema": schema}}
        if model.startswith(self._with_effort):
            output_config["effort"] = "low"
        extra: dict[str, Any] = {}
        if model.startswith(self._with_fallback):
            extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        reply = self.client.beta.messages.create(
            model=model, max_tokens=MAX_OUTPUT_TOKENS, system=system, output_config=output_config,
            messages=[{"role": "user", "content": content}], **extra,
        )
        if reply.stop_reason == "refusal":
            raise AIError("declined")
        if reply.stop_reason == "max_tokens":
            raise AIError("cut_off")
        answer = "".join(b.text for b in reply.content if b.type == "text")
        return RawReply(answer, reply.usage.input_tokens, reply.usage.output_tokens)


class OpenAIProvider:
    default_model = "gpt-6.3-astra"

    def __init__(self, api_key: str, base_url: str | None = None) -> None:
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=TIMEOUT_SECONDS, max_retries=0)

    def list_models(self) -> list[str]:
        ids = [m.id for m in self.client.models.list()]
        return [i for i in ids if i.startswith(("gpt-", "o")) and not any(x in i for x in _NOT_CHAT)]

    def ask(self, *, model: str, system: str, text: str, schema: dict[str, Any], photo: Photo | None) -> RawReply:
        content: list[dict[str, Any]] = [{"type": "input_text", "text": text}]
        if photo:
            content.append({"type": "input_image", "image_url": f"data:{photo.media_type};base64,{photo.b64}", "detail": "auto"})
        reply = self.client.responses.create(
            model=model, instructions=system, input=[{"role": "user", "content": content}], max_output_tokens=MAX_OUTPUT_TOKENS,
            store=False,  # ask OpenAI not to keep the response for later retrieval
            text={"format": {"type": "json_schema", "name": "answer", "strict": True, "schema": schema}},
        )
        parts = [c for item in reply.output if item.type == "message" for c in item.content]
        if any(c.type == "refusal" for c in parts):
            raise AIError("declined")
        if reply.status == "incomplete":
            raise AIError("declined" if reply.incomplete_details and reply.incomplete_details.reason == "content_filter" else "cut_off")
        usage = reply.usage
        return RawReply("".join(c.text for c in parts if c.type == "output_text"), usage.input_tokens if usage else 0, usage.output_tokens if usage else 0)


class GeminiProvider:
    default_model = "gemini-3.8-flash"

    def __init__(self, api_key: str, base_url: str | None = None) -> None:
        options: dict[str, Any] = {"timeout": int(TIMEOUT_SECONDS * 1000), "retry_options": {"attempts": 1}}
        if base_url:
            options["base_url"] = base_url
        self.client = genai.Client(api_key=api_key, http_options=options)

    def list_models(self) -> list[str]:
        ids = [m.name.removeprefix("models/") for m in self.client.models.list() if m.name]
        return [i for i in ids if i.startswith("gemini") and not any(x in i for x in _NOT_CHAT)]

    def ask(self, *, model: str, system: str, text: str, schema: dict[str, Any], photo: Photo | None) -> RawReply:
        content: list[dict[str, Any]] = [{"type": "text", "text": text}]
        if photo:
            content.append({"type": "image", "data": photo.b64, "mime_type": photo.media_type})
        reply = self.client.interactions.create(
            model=model, system_instruction=system, input=content, store=False, timeout=TIMEOUT_SECONDS,
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
        )
        if reply.status == "incomplete":
            raise AIError("cut_off")
        if reply.status != "completed" or not reply.output_text:
            raise AIError("declined")
        usage = reply.usage
        return RawReply(reply.output_text, (usage.total_input_tokens or 0) if usage else 0, (usage.total_output_tokens or 0) if usage else 0)


PROVIDERS: dict[str, type] = {"anthropic": AnthropicProvider, "openai": OpenAIProvider, "gemini": GeminiProvider}

_STATUS_CODES = {400: "failed", 401: "bad_key", 403: "no_access", 404: "no_model", 408: "unreachable", 429: "busy"}


def explain(exc: Exception) -> AIError:
    """Turns any vendor exception into one of our short codes."""
    if isinstance(exc, AIError):
        return exc
    if isinstance(exc, (anthropic.APIConnectionError, openai.APIConnectionError)):
        return AIError("unreachable")
    status = getattr(exc, "status_code", None)
    if status is None and isinstance(exc, genai_errors.APIError):
        status = exc.code
    # Gemini answers 400 for a wrong key, not 401
    if status == 400 and type(exc).__module__.startswith("google.") and "api key" in str(exc).lower():
        return AIError("bad_key")
    if isinstance(status, int):
        return AIError(_STATUS_CODES.get(status, "busy" if status >= 500 else "failed"))
    if "timeout" in type(exc).__name__.lower() or "connect" in type(exc).__name__.lower():
        return AIError("unreachable")
    return AIError("failed")


def ask(provider, *, model: str, system: str, text: str, answer_type: type[T], photo: Photo | None = None) -> tuple[T, RawReply]:
    try:
        raw = provider.ask(model=model, system=system, text=text, schema=portable_schema(answer_type), photo=photo)
    except Exception as exc:
        raise explain(exc) from None
    try:
        return answer_type.model_validate_json(raw.text), raw
    except ValidationError:
        raise AIError("bad_answer") from None


def list_models(provider) -> list[str]:
    try:
        return sorted(provider.list_models())
    except Exception as exc:
        raise explain(exc) from None

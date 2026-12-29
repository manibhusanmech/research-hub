import json
import re
import time
from dataclasses import dataclass
from typing import Any

from openai import AsyncOpenAI, OpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.models.models import LLMSettings

TARGET_EMBEDDING_DIM = 1536


@dataclass
class ResolvedLLMConfig:
    base_url: str
    api_key: str
    model_name: str
    embedding_model: str
    temperature: float


def _normalize_embedding_dim(vec: list[float], target_dim: int = TARGET_EMBEDDING_DIM) -> list[float]:
    if len(vec) == target_dim:
        return vec
    if len(vec) > target_dim:
        return vec[:target_dim]
    return vec + [0.0] * (target_dim - len(vec))


def _extract_json(raw: str) -> Any:
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try finding outermost object or array
        obj_start = text.find("{")
        arr_start = text.find("[")
        candidates = [i for i in (obj_start, arr_start) if i != -1]
        if not candidates:
            raise
        start = min(candidates)
        end_char = "}" if text[start] == "{" else "]"
        end = text.rfind(end_char)
        if end > start:
            return json.loads(text[start : end + 1])
        raise


async def get_active_llm_config_async(db: AsyncSession) -> ResolvedLLMConfig:
    env = get_settings()
    row = (await db.execute(select(LLMSettings).order_by(LLMSettings.id.asc()).limit(1))).scalar_one_or_none()
    if row:
        api_key = decrypt_secret(row.encrypted_api_key) or env.LLM_API_KEY
        return ResolvedLLMConfig(
            base_url=row.base_url or env.LLM_BASE_URL,
            api_key=api_key,
            model_name=row.model_name or env.LLM_MODEL,
            embedding_model=row.embedding_model or env.LLM_EMBEDDING_MODEL,
            temperature=row.temperature if row.temperature is not None else env.LLM_TEMPERATURE,
        )
    return ResolvedLLMConfig(
        base_url=env.LLM_BASE_URL,
        api_key=env.LLM_API_KEY,
        model_name=env.LLM_MODEL,
        embedding_model=env.LLM_EMBEDDING_MODEL,
        temperature=env.LLM_TEMPERATURE,
    )


def get_active_llm_config_sync(db: Session) -> ResolvedLLMConfig:
    env = get_settings()
    row = db.execute(select(LLMSettings).order_by(LLMSettings.id.asc()).limit(1)).scalar_one_or_none()
    if row:
        api_key = decrypt_secret(row.encrypted_api_key) or env.LLM_API_KEY
        return ResolvedLLMConfig(
            base_url=row.base_url or env.LLM_BASE_URL,
            api_key=api_key,
            model_name=row.model_name or env.LLM_MODEL,
            embedding_model=row.embedding_model or env.LLM_EMBEDDING_MODEL,
            temperature=row.temperature if row.temperature is not None else env.LLM_TEMPERATURE,
        )
    return ResolvedLLMConfig(
        base_url=env.LLM_BASE_URL,
        api_key=env.LLM_API_KEY,
        model_name=env.LLM_MODEL,
        embedding_model=env.LLM_EMBEDDING_MODEL,
        temperature=env.LLM_TEMPERATURE,
    )


class AsyncLLMClient:
    def __init__(self, cfg: ResolvedLLMConfig):
        self.cfg = cfg
        self.client = AsyncOpenAI(
            base_url=cfg.base_url,
            api_key=cfg.api_key or "sk-placeholder",
            timeout=90.0,
        )

    async def chat_text(self, messages: list[dict[str, str]], temperature: float | None = None) -> str:
        resp = await self.client.chat.completions.create(
            model=self.cfg.model_name,
            messages=messages,  # type: ignore[arg-type]
            temperature=self.cfg.temperature if temperature is None else temperature,
        )
        return (resp.choices[0].message.content or "").strip()

    async def chat_json(self, messages: list[dict[str, str]], temperature: float | None = None) -> Any:
        try:
            resp = await self.client.chat.completions.create(
                model=self.cfg.model_name,
                messages=messages,  # type: ignore[arg-type]
                temperature=self.cfg.temperature if temperature is None else temperature,
                response_format={"type": "json_object"},
            )
            content = resp.choices[0].message.content or "{}"
            return _extract_json(content)
        except Exception:
            # Fallback if provider does not support response_format=json_object
            raw = await self.chat_text(messages, temperature=temperature)
            return _extract_json(raw)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = await self.client.embeddings.create(
            model=self.cfg.embedding_model,
            input=texts,
        )
        return [_normalize_embedding_dim(item.embedding) for item in resp.data]

    async def test_connection(self) -> dict[str, Any]:
        start = time.perf_counter()
        resp = await self.client.chat.completions.create(
            model=self.cfg.model_name,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_tokens=10,
            temperature=0,
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        reply = (resp.choices[0].message.content or "").strip()
        return {
            "ok": True,
            "model": self.cfg.model_name,
            "base_url": self.cfg.base_url,
            "latency_ms": latency_ms,
            "reply": reply,
        }


class SyncLLMClient:
    def __init__(self, cfg: ResolvedLLMConfig):
        self.cfg = cfg
        self.client = OpenAI(
            base_url=cfg.base_url,
            api_key=cfg.api_key or "sk-placeholder",
            timeout=90.0,
        )

    def chat_text(self, messages: list[dict[str, str]], temperature: float | None = None) -> str:
        resp = self.client.chat.completions.create(
            model=self.cfg.model_name,
            messages=messages,  # type: ignore[arg-type]
            temperature=self.cfg.temperature if temperature is None else temperature,
        )
        return (resp.choices[0].message.content or "").strip()

    def chat_json(self, messages: list[dict[str, str]], temperature: float | None = None) -> Any:
        try:
            resp = self.client.chat.completions.create(
                model=self.cfg.model_name,
                messages=messages,  # type: ignore[arg-type]
                temperature=self.cfg.temperature if temperature is None else temperature,
                response_format={"type": "json_object"},
            )
            content = resp.choices[0].message.content or "{}"
            return _extract_json(content)
        except Exception:
            raw = self.chat_text(messages, temperature=temperature)
            return _extract_json(raw)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = self.client.embeddings.create(
            model=self.cfg.embedding_model,
            input=texts,
        )
        return [_normalize_embedding_dim(item.embedding) for item in resp.data]

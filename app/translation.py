"""Isolated MyMemory translation provider.

Swap this module later without changing the FastAPI routes.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    translation_api_url: str = "https://api.mymemory.translated.net/get"
    translation_api_email: str | None = None
    translation_timeout_seconds: float = 10.0
    max_text_length: int = 500


class TranslationError(Exception):
    """Base error for translation provider failures."""

    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class TranslationProviderError(TranslationError):
    """Upstream provider returned an error or unexpected payload."""


class TranslationTimeoutError(TranslationError):
    """Upstream provider timed out."""

    def __init__(self, message: str = "Translation provider timed out") -> None:
        super().__init__(message, status_code=504)


class TranslationRateLimitError(TranslationError):
    """Upstream provider rate-limited or quota exhausted."""

    def __init__(self, message: str = "Translation provider rate limit exceeded") -> None:
        super().__init__(message, status_code=429)


class TranslationService:
    """Thin client around the MyMemory Translation API."""

    SOURCE_LANGUAGE = "en"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()

    async def translate(self, text: str, target_languages: list[str]) -> dict[str, str]:
        translations: dict[str, str] = {}
        timeout = httpx.Timeout(self.settings.translation_timeout_seconds)

        async with httpx.AsyncClient(timeout=timeout) as client:
            for language in target_languages:
                translations[language] = await self._translate_one(client, text, language)

        return translations

    async def _translate_one(
        self,
        client: httpx.AsyncClient,
        text: str,
        target_language: str,
    ) -> str:
        params: dict[str, str] = {
            "q": text,
            "langpair": f"{self.SOURCE_LANGUAGE}|{target_language}",
        }
        email = (self.settings.translation_api_email or "").strip()
        if email:
            params["de"] = email

        try:
            response = await client.get(self.settings.translation_api_url, params=params)
        except httpx.TimeoutException as exc:
            logger.warning("Translation provider timeout for target=%s", target_language)
            raise TranslationTimeoutError() from exc
        except httpx.RequestError as exc:
            logger.warning("Translation provider request failed for target=%s", target_language)
            raise TranslationProviderError("Translation provider is unavailable") from exc

        if response.status_code == 429:
            logger.warning("Translation provider rate limited for target=%s", target_language)
            raise TranslationRateLimitError()

        if response.status_code >= 500:
            logger.warning(
                "Translation provider server error status=%s target=%s",
                response.status_code,
                target_language,
            )
            raise TranslationProviderError("Translation provider is unavailable")

        if response.status_code >= 400:
            logger.warning(
                "Translation provider client error status=%s target=%s",
                response.status_code,
                target_language,
            )
            raise TranslationProviderError("Translation request was rejected by the provider")

        try:
            payload: dict[str, Any] = response.json()
        except ValueError as exc:
            logger.warning("Translation provider returned non-JSON for target=%s", target_language)
            raise TranslationProviderError("Translation provider returned an invalid response") from exc

        return self._extract_translation(payload, target_language)

    def _extract_translation(self, payload: dict[str, Any], target_language: str) -> str:
        response_status = payload.get("responseStatus")
        quota_finished = payload.get("quotaFinished")

        if quota_finished is True or response_status == 429:
            logger.warning("Translation provider quota finished for target=%s", target_language)
            raise TranslationRateLimitError()

        # MyMemory uses HTTP-like status codes in the JSON body.
        if response_status not in (200, "200"):
            details = str(payload.get("responseDetails") or "")
            lowered = details.lower()
            if "quota" in lowered or "limit" in lowered or "rate" in lowered:
                logger.warning(
                    "Translation provider limit indicated for target=%s",
                    target_language,
                )
                raise TranslationRateLimitError()
            logger.warning(
                "Translation provider returned status=%s for target=%s",
                response_status,
                target_language,
            )
            raise TranslationProviderError("Translation provider failed to translate the text")

        # MyMemory often returns noisy TM hits first; pick the best candidate.
        translated = self._select_best_translation(payload, target_language)
        if not translated:
            logger.warning("Translation provider missing translated text for target=%s", target_language)
            raise TranslationProviderError("Translation provider returned an empty translation")

        # MyMemory sometimes echoes MYMEMORY WARNING messages as the "translation".
        if translated.upper().startswith("MYMEMORY WARNING"):
            logger.warning("Translation provider warning payload for target=%s", target_language)
            raise TranslationRateLimitError()

        return translated

    # Languages that normally use a non-Latin script (reject Latin-only TM junk).
    _NON_LATIN_TARGETS = {
        "hi",
        "mr",
        "gu",
        "bn",
        "ta",
        "te",
        "kn",
        "ml",
        "pa",
        "or",
        "ne",
        "si",
        "ur",
        "ar",
        "fa",
        "he",
        "ja",
        "ko",
        "zh",
        "zh-CN",
        "zh-TW",
        "th",
        "ru",
        "uk",
        "el",
    }

    def _select_best_translation(self, payload: dict[str, Any], target_language: str) -> str | None:
        candidates: list[tuple[float, str]] = []

        response_data = payload.get("responseData") or {}
        primary = response_data.get("translatedText")
        primary_match = response_data.get("match")
        if isinstance(primary, str) and primary.strip():
            candidates.append((self._score_candidate(primary, primary_match, target_language), primary.strip()))

        matches = payload.get("matches") or []
        if isinstance(matches, list):
            for item in matches:
                if not isinstance(item, dict):
                    continue
                text = item.get("translation")
                if not isinstance(text, str) or not text.strip():
                    continue
                candidates.append(
                    (self._score_candidate(text, item.get("match"), target_language), text.strip())
                )

        if not candidates:
            return None

        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    def _score_candidate(self, text: str, match_score: Any, target_language: str) -> float:
        try:
            score = float(match_score) if match_score is not None else 0.0
        except (TypeError, ValueError):
            score = 0.0

        base_lang = target_language.split("-", 1)[0]
        expects_non_latin = (
            target_language in self._NON_LATIN_TARGETS or base_lang in self._NON_LATIN_TARGETS
        )
        has_non_latin = any(ord(ch) > 127 and ch.isalpha() for ch in text)

        if expects_non_latin:
            # Prefer real script output over Latin transliteration / bad TM rows.
            score += 2.0 if has_non_latin else -2.0

        return score

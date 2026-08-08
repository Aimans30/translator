import re
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

# ISO 639-1 (2 letters) optionally followed by region (e.g. en, hi, zh-CN, pt-BR).
LANGUAGE_CODE_PATTERN = re.compile(r"^[a-z]{2}(?:-[A-Za-z]{2})?$")


class TranslateRequest(BaseModel):
    text: Annotated[str, Field(min_length=1, max_length=500, description="English source text")]
    target_languages: Annotated[
        list[str],
        Field(min_length=1, max_length=20, description="One or more target language codes"),
    ]

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text cannot be empty")
        # MyMemory limits q to 500 bytes (UTF-8).
        if len(cleaned.encode("utf-8")) > 500:
            raise ValueError("text exceeds the 500-byte provider limit")
        return cleaned

    @field_validator("target_languages")
    @classmethod
    def validate_language_codes(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("at least one target language must be provided")

        normalized: list[str] = []
        seen: set[str] = set()
        for code in value:
            if not isinstance(code, str) or not code.strip():
                raise ValueError("language codes must be non-empty strings")
            normalized_code = code.strip().lower()
            # Preserve region casing style as xx-yy for codes like zh-cn -> zh-CN.
            if "-" in normalized_code:
                lang, region = normalized_code.split("-", 1)
                normalized_code = f"{lang}-{region.upper()}"
            if not LANGUAGE_CODE_PATTERN.match(normalized_code):
                raise ValueError(
                    f"invalid language code '{code}'; expected ISO 639-1 "
                    "(e.g. 'hi') or language-region (e.g. 'zh-CN')"
                )
            if normalized_code not in seen:
                seen.add(normalized_code)
                normalized.append(normalized_code)
        return normalized


class TranslateResponse(BaseModel):
    source_language: str = "en"
    translations: dict[str, str]


class HealthResponse(BaseModel):
    status: str

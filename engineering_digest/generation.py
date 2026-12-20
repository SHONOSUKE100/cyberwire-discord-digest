"""Shared Gemini order and failover for all channels, including article ranking."""
import logging
import os
import time
from typing import Any

from google import genai
from google.genai import errors as genai_errors


HYDROGEN = "gemini-4-hydrogen"
DEFAULT_GEMINI_MODELS = (HYDROGEN, "gemini-3.8-flash", "gemini-3.6-flash")


def configured_gemini_models() -> tuple[str, ...]:
    raw = os.getenv("GEMINI_MODELS", "").strip()
    if not raw:
        legacy_model = os.getenv("GEMINI_MODEL", "").strip()
        raw = legacy_model or ",".join(DEFAULT_GEMINI_MODELS)
    models = tuple(dict.fromkeys(part.strip() for part in raw.split(",") if part.strip()))
    if not models:
        raise RuntimeError("No Gemini models were configured")
    invalid = [model for model in models if model != HYDROGEN and ("flash" not in model.lower() or "lite" in model.lower())]
    if invalid:
        raise RuntimeError(
            "Only Gemini 4 Hydrogen and non-Lite Gemini Flash models are allowed: " + ", ".join(invalid)
        )
    return models


def is_retryable_gemini_error(error: Exception) -> bool:
    return isinstance(error, genai_errors.APIError) and error.code in {
        429,
        500,
        502,
        503,
        504,
    }


def generate_with_model_fallback(client: genai.Client, contents: Any, *, config: Any = None) -> tuple[str, str]:
    models = configured_gemini_models()
    for index, model in enumerate(models):
        try:
            logging.info("Generating with Gemini model: %s", model)
            kwargs = {'config': config} if config is not None else {}
            try:
                response = client.models.generate_content(model=model, contents=contents, **kwargs)
            except genai_errors.APIError as busy:
                if model != HYDROGEN or busy.code != 503:
                    raise
                # Brief capacity failures are common on Hydrogen. Do not retry quota errors.
                logging.warning("Hydrogen returned 503, retrying once after 5 seconds")
                time.sleep(5)
                response = client.models.generate_content(model=model, contents=contents, **kwargs)
            if not response.text:
                raise RuntimeError(f"Gemini returned an empty response: {model}")
            return response.text.strip(), model
        except Exception as error:
            has_fallback = index < len(models) - 1
            # A model not yet available to this API project can return NOT_FOUND.
            unavailable = (model == HYDROGEN and isinstance(error, genai_errors.APIError)
                           and error.code == 404)
            if not has_fallback or not (unavailable or is_retryable_gemini_error(error)):
                raise
            logging.warning(
                "Gemini model %s is temporarily unavailable (%s); falling back to %s",
                model,
                getattr(error, "code", type(error).__name__),
                models[index + 1],
            )
    raise RuntimeError("All configured Gemini models failed")

from __future__ import annotations

import logging
from threading import Lock
from typing import Any

logger = logging.getLogger(__name__)


class ReviewModelFactory:
    _lock = Lock()
    _cached_chat_model: Any | None = None
    _cached_model_config: tuple[str, str, str] | None = None

    @staticmethod
    def create_chat_model(settings: dict[str, Any]) -> Any:
        base_url = str(settings.get("REVIEW_MODEL_BASE_URL", "")).strip()
        api_key = str(settings.get("REVIEW_MODEL_API_KEY", "")).strip()
        model_name = str(settings.get("REVIEW_MODEL_NAME", "")).strip()

        if not base_url or not api_key or not model_name:
            raise ValueError("missing REVIEW_MODEL_BASE_URL/REVIEW_MODEL_API_KEY/REVIEW_MODEL_NAME")

        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("langchain-openai is required for review model") from exc

        model_config = (base_url, api_key, model_name)
        with ReviewModelFactory._lock:
            if (
                ReviewModelFactory._cached_chat_model is not None
                and ReviewModelFactory._cached_model_config == model_config
            ):
                return ReviewModelFactory._cached_chat_model

            logger.info(
                "review model initialized",
                extra={
                    "model_name": model_name,
                    "base_url": base_url,
                },
            )
            model = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url,
                temperature=0,
            )
            ReviewModelFactory._cached_chat_model = model
            ReviewModelFactory._cached_model_config = model_config
            return model

from __future__ import annotations

import logging
from pathlib import Path
import re
from typing import Any

logger = logging.getLogger(__name__)

_PLACEHOLDER_RE = re.compile(r"\$\{([^}]+)\}")


class PromptTemplateLoader:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self._cache: dict[str, str] = {}

    def load(self, template_name: str) -> str:
        logger.info("prompt.load.start", extra={"template_name": template_name, "prompt_dir": str(self.base_dir)})
        cached = self._cache.get(template_name)
        if cached is not None:
            logger.info("prompt.load.done", extra={"template_name": template_name, "cached": True})
            return cached

        path = self.base_dir / template_name
        if not path.exists():
            logger.error("prompt.load.failed", extra={"template_name": template_name, "path": str(path), "reason": "NOT_FOUND"})
            raise FileNotFoundError(f"prompt template not found: {path}")

        text = path.read_text(encoding="utf-8")
        self._cache[template_name] = text
        logger.info("prompt.load.done", extra={"template_name": template_name, "cached": False})
        return text

    def render(self, template_name: str, variables: dict[str, Any]) -> str:
        logger.info("prompt.render.start", extra={"template_name": template_name})
        template = self.load(template_name)
        required = {match.group(1) for match in _PLACEHOLDER_RE.finditer(template)}
        missing = sorted(k for k in required if k not in variables)
        if missing:
            logger.error("prompt.render.failed", extra={"template_name": template_name, "missing_variables": ",".join(missing)})
            raise ValueError(f"missing template variables for {template_name}: {', '.join(missing)}")

        rendered = template
        for key in required:
            rendered = rendered.replace(f"${{{key}}}", str(variables.get(key, "")))
        logger.info("prompt.render.done", extra={"template_name": template_name, "required_count": len(required)})
        return rendered

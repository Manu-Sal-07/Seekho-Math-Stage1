"""Dual read of a photo: two independent models, reconciled, cached by image hash."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path

from app.core.settings import BACKEND_DIR, Settings
from app.providers.base import Candidate
from app.providers.router import AllProvidersFailed, ModelRouter
from app.services.image import NormalizedImage
from app.services.reader_schema import ReaderInfo, ReadResponse, ReadResult
from app.services.reconcile import reconcile

log = logging.getLogger(__name__)

PROMPT_PATH = BACKEND_DIR / "app" / "prompts" / "reader.md"
USER_PROMPT = "Transcribe this notebook page exactly as written, following your rules."


class ReaderUnavailable(RuntimeError):
    """No reader could read the page; the UI should offer manual entry."""


def _slug(c: Candidate) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", c.label)


class Reader:
    def __init__(self, settings: Settings, router: ModelRouter) -> None:
        self._settings = settings
        self._router = router
        self._system = PROMPT_PATH.read_text(encoding="utf-8")
        self._cache_dir: Path = settings.storage_path / "cache"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        cfg = settings.config.get("reader", {})
        self._agree = cfg.get("agree_similarity", 0.92)
        self._min_conf = cfg.get("min_line_confidence", 0.70)

    def _read_one(
        self, role: str, image: NormalizedImage, skip: Candidate | None
    ) -> tuple[ReadResult, Candidate]:
        # If the secondary would use the very same model as the primary, it adds no independence.
        if skip is not None:
            first = self._router.first_available(role)
            if first is not None and first.label == skip.label:
                raise AllProvidersFailed(role, [f"would reuse {skip.label}; not independent"])
        return self._router.generate_json(
            role,
            prompt=USER_PROMPT,
            schema=ReadResult,
            system=self._system,
            image=image.data,
            timeout_key="read",
        )

    async def read(self, image: NormalizedImage) -> ReadResponse:
        p_cand = self._router.first_available("reader_primary")
        s_cand = self._router.first_available("reader_secondary")
        p_slug = _slug(p_cand) if p_cand else "none"
        s_slug = _slug(s_cand) if s_cand else "none"
        key = f"{image.sha256}__{p_slug}__{s_slug}"
        cache_file = self._cache_dir / f"read_{key}.json"
        if cache_file.exists():
            resp = ReadResponse.model_validate_json(cache_file.read_text(encoding="utf-8"))
            resp.cached = True
            return resp

        primary_task = asyncio.to_thread(self._read_one, "reader_primary", image, None)
        secondary_task = asyncio.to_thread(self._read_one, "reader_secondary", image, p_cand)
        p_res, s_res = await asyncio.gather(primary_task, secondary_task, return_exceptions=True)

        notes: list[str] = []
        if isinstance(p_res, BaseException):
            if isinstance(s_res, BaseException):
                raise ReaderUnavailable(f"{p_res} || {s_res}") from p_res
            # Primary failed but the secondary worked: promote it, and say so.
            notes.append(f"Primary reader failed ({p_res}); using the secondary alone.")
            primary, primary_used = s_res
            secondary, secondary_used = None, None
        else:
            primary, primary_used = p_res
            if isinstance(s_res, BaseException):
                notes.append(f"Second reader unavailable: {s_res}")
                secondary, secondary_used = None, None
            else:
                secondary, secondary_used = s_res
                if secondary_used.label == primary_used.label:
                    # Failover can land both roles on one model; agreement would be meaningless.
                    notes.append(
                        f"Both reads used {primary_used.label}, so there was no independent check."
                    )
                    secondary, secondary_used = None, None

        lines, warnings = reconcile(
            primary, secondary, agree_similarity=self._agree, min_confidence=self._min_conf
        )
        resp = ReadResponse(
            image_sha256=image.sha256,
            width=image.width,
            height=image.height,
            question_text=primary.question_text,
            lines=lines,
            non_math_text=primary.non_math_text,
            other_questions=primary.other_questions,
            readers=ReaderInfo(
                primary=primary_used.label,
                secondary=secondary_used.label if secondary_used else None,
                notes=notes,
            ),
            warnings=warnings,
        )
        if resp.other_questions:
            resp.warnings.append(
                "This page has more than one question. Only the first one is checked; "
                "take a separate photo for the others."
            )
        cache_file.write_text(resp.model_dump_json(), encoding="utf-8")
        log.info("read %s lines=%d primary=%s secondary=%s", image.sha256[:8], len(lines),
                 primary_used.label, secondary_used.label if secondary_used else None)  # fmt: skip
        return resp


def load_labels_json(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))

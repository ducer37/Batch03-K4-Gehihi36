from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Iterator, Literal


StepStatus = Literal["ok", "warn", "stop", "error", "skip"]

STATUS_ICON: dict[str, str] = {
    "ok": "✔",
    "warn": "!",
    "stop": "■",
    "error": "✖",
    "skip": "-",
}


@dataclass(slots=True)
class PipelineStep:
    """One observable decision made by the engine while answering a query."""

    order: int
    step_id: str
    label: str
    status: StepStatus = "ok"
    detail: str = ""
    duration_ms: int = 0
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class StepDraft:
    """Mutable handle a pipeline stage fills in while it runs."""

    status: StepStatus = "ok"
    detail: str = ""
    data: dict[str, Any] = field(default_factory=dict)

    def set(self, detail: str | None = None, *, status: StepStatus | None = None, **data: Any) -> "StepDraft":
        if detail is not None:
            self.detail = detail
        if status is not None:
            self.status = status
        self.data.update({key: value for key, value in data.items() if value is not None})
        return self

    def warn(self, detail: str, **data: Any) -> "StepDraft":
        return self.set(detail, status="warn", **data)

    def stop(self, detail: str, **data: Any) -> "StepDraft":
        return self.set(detail, status="stop", **data)


class StepTrace:
    """Collects pipeline steps and optionally streams them out as they finish."""

    def __init__(self, on_step: Callable[[PipelineStep], None] | None = None) -> None:
        self.steps: list[PipelineStep] = []
        self._on_step = on_step

    @contextmanager
    def step(self, step_id: str, label: str) -> Iterator[StepDraft]:
        draft = StepDraft()
        started = time.perf_counter()
        try:
            yield draft
        except Exception as exc:  # pragma: no cover - defensive, engine errors bubble up
            draft.set(f"{type(exc).__name__}: {exc}", status="error")
            self._append(step_id, label, draft, started)
            raise
        self._append(step_id, label, draft, started)

    def record(self, step_id: str, label: str, detail: str = "", *, status: StepStatus = "ok", **data: Any) -> None:
        draft = StepDraft(status=status, detail=detail, data={k: v for k, v in data.items() if v is not None})
        self._append(step_id, label, draft, time.perf_counter())

    def to_list(self) -> list[dict[str, Any]]:
        return [step.to_dict() for step in self.steps]

    def render_lines(self) -> list[str]:
        """Plain-text timeline, used by the CLI so a run is readable without the UI."""
        return render_step_lines(self.to_list())

    def _append(self, step_id: str, label: str, draft: StepDraft, started: float) -> None:
        step = PipelineStep(
            order=len(self.steps) + 1,
            step_id=step_id,
            label=label,
            status=draft.status,
            detail=draft.detail,
            duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            data=draft.data,
        )
        self.steps.append(step)
        if self._on_step is not None:
            try:
                self._on_step(step)
            except Exception:
                # Observability must never break the user-facing answer path.
                pass


def render_step_lines(steps: list[dict[str, Any]]) -> list[str]:
    """Render already-serialized steps (trace file, API payload) as a readable timeline."""
    lines: list[str] = []
    for step in steps:
        lines.extend(render_step(step))
    return lines


def render_step(step: dict[str, Any]) -> list[str]:
    icon = STATUS_ICON.get(str(step.get("status")), "•")
    lines = [f"{icon} [{int(step.get('order') or 0):02d}] {step.get('label', '')} ({step.get('duration_ms', 0)}ms)"]
    if step.get("detail"):
        lines.append(f"      {step['detail']}")
    for key, value in (step.get("data") or {}).items():
        lines.append(f"      · {key}: {_compact(value)}")
    return lines


def _compact(value: Any, limit: int = 120) -> str:
    if isinstance(value, (list, tuple)):
        text = ", ".join(str(item) for item in value) or "-"
    elif isinstance(value, dict):
        text = ", ".join(f"{key}={item}" for key, item in value.items()) or "-"
    else:
        text = str(value)
    return text if len(text) <= limit else f"{text[: limit - 3]}..."

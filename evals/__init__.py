"""Keep retrieval evaluation usable without the optional Ragas stack."""

from evals.pipeline import run_pipeline, load_golden_dataset
from evals.guardrails_eval import run_guardrails_eval, compute_guardrails_metrics

__all__ = [
    "run_pipeline", "load_golden_dataset", "run_guardrails_eval",
    "compute_guardrails_metrics", "run_all_metrics",
]


def __getattr__(name):
    if name == "run_all_metrics":
        from evals.metrics import run_all_metrics

        return run_all_metrics
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

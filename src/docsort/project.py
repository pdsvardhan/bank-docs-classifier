"""Projects measured cost per file onto the brief's bucket of 5,000,000 files."""
from dataclasses import dataclass
from typing import Mapping

from docsort.rates import BRIEF_FORMAT_SHARES, BUDGET_RS, N_FILES, PROJECTION_BUFFER


@dataclass(frozen=True)
class Projection:
    per_format: dict[str, float]          # rupees per file used for each of the brief's ten formats
    assumed_formats: tuple[str, ...]      # formats not measured, priced at the measured mean
    before_buffer: float
    buffer: float
    total: float
    within_budget: bool


def project_bill(cost_per_file: Mapping[str, float], fixed_costs: float = 0.0,
                 n_files: int = N_FILES, buffer_share: float = PROJECTION_BUFFER,
                 shares: Mapping[str, float] = BRIEF_FORMAT_SHARES) -> Projection:
    """Weights the measured cost of each format by its share of the bucket.

    A format with no measurement is priced at the share-weighted mean of the
    measured ones and listed in `assumed_formats`. Formats the brief does not
    list are ignored."""
    measured = {fmt: cost for fmt, cost in cost_per_file.items() if fmt in shares}
    if not measured:
        raise ValueError("no measured costs")
    mean = sum(shares[f] * cost for f, cost in measured.items()) / sum(shares[f] for f in measured)
    per_format = {fmt: measured.get(fmt, mean) for fmt in shares}
    before_buffer = n_files * sum(shares[f] * per_format[f] for f in shares) + fixed_costs
    buffer = before_buffer * buffer_share
    total = before_buffer + buffer
    return Projection(per_format, tuple(f for f in shares if f not in measured),
                      before_buffer, buffer, total, total <= BUDGET_RS)


def scaled_cost(steps: Mapping[str, float], step_scale: Mapping[str, float]) -> float:
    """What one file's steps cost when some are priced at a share of what was spent on them.

    `steps` maps a step's name to its rupees; `step_scale` maps the start of a step's name to
    the share to bill. The prototype spot-checks one accepted file in ten so the mechanism
    has something to show; the design prices one in two hundred."""
    total = 0.0
    for step, rupees in steps.items():
        share = next((scale for prefix, scale in step_scale.items() if step.startswith(prefix)), 1.0)
        total += rupees * share
    return total

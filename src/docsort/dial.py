"""The budget dial: how the run changes its own behaviour when spending drifts.

At each checkpoint the run forecasts its final bill and compares it with the money
it may plan with. One dial then moves at most one level. A lower level spends more
on each file to get more of them right; a higher level spends less and sends more
files to a person. The cap itself is never planned past: when the money left cannot
cover the files left at the cheapest path, unsure files go to a person.

The forecast is what has been spent plus the files left priced at what a file has
cost since the present level began. Pricing them at the whole run's average would
keep tightening after a level had already brought the cost down."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Level:
    number: int
    accept_target: float       # share of accepted ordinary labels that must be right
    critical_target: float     # the same for a label of a critical type
    llm_limit: int             # tokens of text a file may send to the LLM
    deeper_call: bool          # whether one deeper LLM call is allowed after "unsure" or a critical hint
    llm_for_all: bool          # False: only files with a hint of a critical type may use the LLM
    second_looks: bool         # whether an accepted label may be checked once more
    reread_any: bool = False   # whether any unsettled picture is read again, not only one with few words


# The design's five levels (design section 6).
LEVELS: tuple[Level, ...] = (
    Level(0, 0.99, 0.99, 1200, True, True, True, reread_any=True),       # well under budget
    Level(1, 0.97, 0.98, 600, True, True, False, reread_any=True),       # on track: the default
    Level(2, 0.97, 0.98, 450, True, True, False),       # slightly over
    Level(3, 0.95, 0.98, 300, False, True, False),      # clearly over
    Level(4, 0.95, 0.98, 300, False, False, False),     # about to breach
)
# Forecast divided by the money that may be planned with: under the first step level 0 is wanted,
# up to the second level 1, and so on; above the last, level 4.
STEPS = (0.80, 1.00, 1.10, 1.25)
_CLOSE = 1e-9


class Dial:
    """`budget` is the money for the run's files only; a fixed cost such as the pilot's is taken
    off before the dial is made. `reserve` of it is held back until the last fifth of the files."""

    def __init__(self, budget: float, n_files: int, start_level: int = 1, reserve: float = 0.15) -> None:
        self.budget = budget
        self.n_files = n_files
        self.reserve = reserve
        self.level = LEVELS[start_level]
        self.path: list[tuple[int, float, int]] = []      # (files done, forecast, level number after the checkpoint)
        self._level_began = (0, 0.0)                      # files done and money spent when the present level began

    def checkpoint(self, files_done: int, spent: float) -> Level:
        """Forecasts the bill and moves the dial at most one level toward the level that fits it."""
        began_at, spent_then = self._level_began
        if files_done <= began_at:
            return self.level
        a_file_costs = (spent - spent_then) / (files_done - began_at)
        forecast = spent + a_file_costs * (self.n_files - files_done)
        usable = self.budget if files_done >= 0.8 * self.n_files else self.budget * (1 - self.reserve)
        ratio = forecast / usable if usable > 0 else float("inf")
        wanted = (ratio >= STEPS[0] - _CLOSE) + sum(ratio > step + _CLOSE for step in STEPS[1:])
        number = self.level.number + (wanted > self.level.number) - (wanted < self.level.number)
        if number != self.level.number:
            self.level = LEVELS[number]
            self._level_began = (files_done, spent)
        self.path.append((files_done, forecast, number))
        return self.level

    def can_afford(self, files_done: int, spent: float, cheapest_per_file: float) -> bool:
        """Whether the money left still covers every file left at the cheapest path."""
        return spent + cheapest_per_file * (self.n_files - files_done) <= self.budget + _CLOSE

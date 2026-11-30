"""Cost ledger: every read, second and token is billed at the brief's rates."""
import time
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, Literal

from docsort.rates import BRIEF_RATES, Rates

Kind = Literal["cpu", "t4", "a100", "llm_in", "llm_out", "read"]


@dataclass(frozen=True)
class Charge:
    step: str
    kind: Kind
    quantity: float      # seconds, tokens or reads, after the laptop factor
    rupees: float
    file_key: str | None


class CostMeter:
    """Records what a run spends. Laptop seconds are multiplied by `laptop_factor`
    before billing, as a cautious allowance for slower cloud machines."""

    def __init__(self, rates: Rates = BRIEF_RATES, laptop_factor: float = 2.0) -> None:
        self.rates = rates
        self.laptop_factor = laptop_factor
        self._charges: list[Charge] = []
        self._by_file: dict[str, float] = defaultdict(float)

    def _add(self, step: str, kind: Kind, quantity: float, unit_price: float,
             file_key: str | None) -> float:
        if quantity < 0:
            raise ValueError(f"cannot bill a negative quantity ({quantity}) for step {step!r}")
        rupees = quantity * unit_price
        self._charges.append(Charge(step, kind, quantity, rupees, file_key))
        if file_key is not None:
            self._by_file[file_key] += rupees
        return rupees

    def spent_on(self, file_key: str) -> float:
        """What one file has cost so far. Kept as the run goes, so asking is cheap."""
        return self._by_file.get(file_key, 0.0)

    def mark(self) -> int:
        """A place in the ledger, to read back from later."""
        return len(self._charges)

    def steps_since(self, mark: int) -> tuple[str, ...]:
        """The step of every charge made since `mark`, in order."""
        return tuple(charge.step for charge in self._charges[mark:])

    def cpu(self, step: str, seconds: float, file_key: str | None = None) -> float:
        return self._add(step, "cpu", seconds * self.laptop_factor, self.rates.core_second, file_key)

    def gpu(self, step: str, seconds: float, kind: Literal["t4", "a100"] = "t4",
            file_key: str | None = None) -> float:
        if kind == "t4":
            price = self.rates.t4_second
        elif kind == "a100":
            price = self.rates.a100_second
        else:
            raise ValueError(f"unknown GPU kind {kind!r}")
        return self._add(step, kind, seconds * self.laptop_factor, price, file_key)

    def tokens(self, step: str, tokens_in: int, tokens_out: int,
               file_key: str | None = None) -> float:
        return (self._add(step, "llm_in", tokens_in, self.rates.token_in, file_key)
                + self._add(step, "llm_out", tokens_out, self.rates.token_out, file_key))

    def read(self, file_key: str, step: str = "read") -> float:
        return self._add(step, "read", 1, self.rates.read, file_key)

    @contextmanager
    def timed_cpu(self, step: str, file_key: str | None = None) -> Iterator[None]:
        """Bills the wall-clock time of the block as CPU time."""
        start = time.perf_counter()
        try:
            yield
        finally:
            self.cpu(step, time.perf_counter() - start, file_key)

    @property
    def charges(self) -> tuple[Charge, ...]:
        return tuple(self._charges)

    def total(self) -> float:
        return sum(c.rupees for c in self._charges)

    def by_step(self) -> dict[str, float]:
        totals: dict[str, float] = defaultdict(float)
        for c in self._charges:
            totals[c.step] += c.rupees
        return dict(totals)

    def by_file(self) -> dict[str, float]:
        return dict(self._by_file)

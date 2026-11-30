"""The brief's rate card, budget and format mix."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rates:
    cpu_rs_per_hour: float = 32.0      # one machine with `cpu_cores` cores
    cpu_cores: int = 8
    t4_rs_per_hour: float = 80.0
    a100_rs_per_hour: float = 320.0
    llm_in_rs_per_mtok: float = 22.0   # per million tokens read
    llm_out_rs_per_mtok: float = 88.0  # per million tokens written
    read_rs_per_1000: float = 0.033    # per 1,000 file reads

    @property
    def core_second(self) -> float:
        return self.cpu_rs_per_hour / (self.cpu_cores * 3600)

    @property
    def t4_second(self) -> float:
        return self.t4_rs_per_hour / 3600

    @property
    def a100_second(self) -> float:
        return self.a100_rs_per_hour / 3600

    @property
    def token_in(self) -> float:
        return self.llm_in_rs_per_mtok / 1_000_000

    @property
    def token_out(self) -> float:
        return self.llm_out_rs_per_mtok / 1_000_000

    @property
    def read(self) -> float:
        return self.read_rs_per_1000 / 1000


BRIEF_RATES = Rates()

BUDGET_RS = 100_000.0
N_FILES = 5_000_000
BUDGET_PER_FILE = BUDGET_RS / N_FILES

# How a prototype run is priced for the real bucket (design section 9).
PROJECTION_BUFFER = 0.15            # added to the projected bill, for what a prototype cannot see
PILOT_FILES_AT_FULL_SCALE = 5000    # the pilot is a fixed number of files, whatever the bucket's size
PRICED_SPOT_SHARE = 0.005           # the share of accepted files the design spot-checks

# Share of the bucket in each format, from the brief's inventory table.
BRIEF_FORMAT_SHARES: dict[str, float] = {
    "pdf": 0.45,
    "jpg": 0.18,
    "tiff": 0.10,
    "docx": 0.08,
    "png": 0.06,
    "eml": 0.05,
    "xlsx": 0.04,
    "txt": 0.02,
    "pptx": 0.015,
    "other": 0.005,
}

# Every format the opener can report, as the brief's inventory counts it.
BRIEF_FORMAT_OF: dict[str, str] = {
    "pdf": "pdf", "jpg": "jpg", "tiff": "tiff", "docx": "docx", "png": "png", "eml": "eml", "msg": "eml",
    "xlsx": "xlsx", "txt": "txt", "pptx": "pptx", "rtf": "other", "csv": "other", "zip": "other",
    "ole": "other", "unknown": "other", "empty": "other",
}

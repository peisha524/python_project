import json
import math
from pathlib import Path


class Leaderboard:
    """Keep the ten fastest single-player race times on this computer."""

    LIMIT = 10
    FILE_PATH = Path(__file__).resolve().parents[1] / "leaderboard.json"

    def __init__(self, file_path: Path | None = None):
        self.file_path = file_path or self.FILE_PATH
        self.records = self._load()

    def _load(self) -> list[float]:
        try:
            raw_records = json.loads(self.file_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            return []
        if not isinstance(raw_records, list):
            return []

        records = []
        for value in raw_records:
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
            ):
                records.append(float(value))
        return sorted(records)[:self.LIMIT]

    def add_result(self, elapsed_seconds: float) -> int | None:
        """Save a finish time and return its one-based rank if it makes the top ten."""
        if not math.isfinite(elapsed_seconds) or elapsed_seconds < 0:
            raise ValueError("elapsed_seconds must be a finite, non-negative number")

        result = round(float(elapsed_seconds), 3)
        self.records.append(result)
        self.records.sort()
        self.records = self.records[:self.LIMIT]
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            temp_path = self.file_path.with_suffix(self.file_path.suffix + ".tmp")
            temp_path.write_text(
                json.dumps(self.records, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temp_path.replace(self.file_path)
        except OSError:
            # Keep this run's result in memory even when the record file is read-only.
            pass

        try:
            return self.records.index(result) + 1
        except ValueError:
            return None

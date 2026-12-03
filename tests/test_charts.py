"""Chart generation tests (headless, file-based assertions)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.analytics import ProductivityAnalyzer
from src.charts import generate_all
from src.demo_data import build_demo_tasks
from tests.helpers import TODAY

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class ChartGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tempdir = tempfile.TemporaryDirectory()
        self.out_dir = Path(self._tempdir.name) / "reports"

    def tearDown(self) -> None:
        self._tempdir.cleanup()

    def test_generate_all_creates_five_png_files(self) -> None:
        analyzer = ProductivityAnalyzer(build_demo_tasks(TODAY), today=TODAY)
        charts = generate_all(analyzer, self.out_dir)
        self.assertEqual(len(charts), 5)
        for key, path in charts.items():
            self.assertTrue(path.exists(), key)
            self.assertGreater(path.stat().st_size, 5_000, key)
            with path.open("rb") as handle:
                self.assertEqual(handle.read(8), PNG_SIGNATURE, key)

    def test_empty_dataset_still_produces_placeholder_charts(self) -> None:
        analyzer = ProductivityAnalyzer([], today=TODAY)
        charts = generate_all(analyzer, self.out_dir)
        self.assertEqual(len(charts), 5)
        for path in charts.values():
            self.assertGreater(path.stat().st_size, 1_000)

    def test_charts_are_regenerated_without_error(self) -> None:
        analyzer = ProductivityAnalyzer(build_demo_tasks(TODAY), today=TODAY)
        first = generate_all(analyzer, self.out_dir)
        second = generate_all(analyzer, self.out_dir)
        self.assertEqual(set(first), set(second))
        for path in second.values():
            self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()

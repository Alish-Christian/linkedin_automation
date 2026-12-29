import os
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

import db


class CsvSaveOrderingTests(unittest.TestCase):
    def _assert_saved_newest_first(self, setting, save, filename):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, filename)
            rows = pd.DataFrame({
                "timestamp": ["2026-01-01 09:00:00", "2026-01-03 09:00:00", "2026-01-02 09:00:00"],
                "value": ["oldest", "newest", "middle"],
            })
            with patch.object(db.C, setting, path):
                save(rows)
            saved = pd.read_csv(path)
            self.assertEqual(saved["value"].tolist(), ["newest", "middle", "oldest"])

    def test_recruiters_saved_newest_scrape_first(self):
        self._assert_saved_newest_first("RECRUITERS_CSV", db.save_recruiters, "recruiters.csv")

    def test_email_history_saved_newest_email_first(self):
        self._assert_saved_newest_first("HISTORY_CSV", db.save_history, "email_sent_history.csv")

    def test_job_listings_saved_newest_first(self):
        self._assert_saved_newest_first("JOBS_CSV", db.save_jobs, "linkedin_jobs.csv")


class EmptyCsvLoadTests(unittest.TestCase):
    def test_empty_recruiter_csv_loads_with_expected_columns(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "recruiters.csv")
            with open(path, "w", encoding="utf-8"):
                pass
            with patch.object(db.C, "RECRUITERS_CSV", path):
                records = db.load_recruiters()
            self.assertTrue(records.empty)
            self.assertEqual(records.columns.tolist(), db.REC_COLS)


if __name__ == "__main__":
    unittest.main()

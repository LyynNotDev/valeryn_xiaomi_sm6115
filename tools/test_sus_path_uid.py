#!/usr/bin/env python3
"""Regression test for isolated UID handling in the SUS_PATH UID filter."""
from pathlib import Path
import unittest

SOURCE = (Path(__file__).resolve().parents[1] / "fs/susfs.c").read_text()


class SusPathUidTests(unittest.TestCase):
    def test_isolated_uids_cannot_pass_the_sus_path_uid_filter(self) -> None:
        start = SOURCE.index("bool susfs_is_uid_allowed_for_sus_path(uid_t uid) {")
        body = SOURCE[start:SOURCE.index("\n}", start) + 2]
        self.assertIn("if (uid >= 90000)\n\t\treturn false;", body)
        self.assertNotIn("if (uid >= 90000)\n\t\treturn true;", body)

    def test_normal_out_of_range_uids_remain_denied(self) -> None:
        start = SOURCE.index("bool susfs_is_uid_allowed_for_sus_path(uid_t uid) {")
        body = SOURCE[start:SOURCE.index("\n}", start) + 2]
        self.assertIn("uid < SUSFS_UID_FILTER_MIN_UID", body)
        self.assertIn("uid > SUSFS_UID_FILTER_MAX_UID", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)

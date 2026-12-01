#!/usr/bin/env python3
"""Regression test for NULL-safe RCU bitmap releases on legacy kernels."""
from pathlib import Path
import re
import unittest

SOURCE_PATH = Path(__file__).resolve().parents[1] / "fs/susfs.c"
SOURCE = SOURCE_PATH.read_text()


class SusfsRcuNullTests(unittest.TestCase):
    def test_old_rcu_bitmaps_are_null_checked_before_free(self) -> None:
        calls = list(re.finditer(r"^[ \t]*kfree_rcu\(old_bitmap, rcu\);", SOURCE, re.MULTILINE))
        self.assertEqual(4, len(calls), "expected both UID-filter implementations to have two RCU releases each")

        missing_guards = []
        for call in calls:
            line = SOURCE.count("\n", 0, call.start()) + 1
            prefix = SOURCE[:call.start()].rstrip()
            previous_line = prefix.rsplit("\n", 1)[-1].strip()
            if previous_line != "if (old_bitmap)":
                missing_guards.append(f"fs/susfs.c:{line}: previous statement is {previous_line!r}")

        self.assertFalse(
            missing_guards,
            "unguarded kfree_rcu(NULL) on legacy 4.19:\n" + "\n".join(missing_guards),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

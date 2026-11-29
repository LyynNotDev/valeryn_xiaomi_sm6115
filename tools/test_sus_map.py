#!/usr/bin/env python3
"""Regression tests for SUS_MAP flag write/read symmetry."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEF = (ROOT / "include/linux/susfs_def.h").read_text()
SUSFS = (ROOT / "fs/susfs.c").read_text()
MMU = (ROOT / "fs/proc/task_mmu.c").read_text()


class SusMapTests(unittest.TestCase):
    def test_map_filter_reads_the_same_flag_set_by_add_sus_map(self) -> None:
        setter = SUSFS[SUSFS.index("void susfs_add_sus_map"):SUSFS.index("/* priority uid filter */")]
        self.assertIn("set_bit(AS_FLAGS_SUS_MAP, &inode->i_mapping->flags)", setter)
        macro = DEF[DEF.index("#define SUSFS_IS_INODE_SUS_MAP"):DEF.index("#define SUSFS_IS_INODE_OPEN_REDIRECT_WITHOUT_UID_CHECK")]
        self.assertIn("test_bit(AS_FLAGS_SUS_MAP, &inode->i_mapping->flags)", macro)
        self.assertNotIn("test_bit(AS_FLAGS_SUS_MAP, &inode->i_state)", macro)

    def test_map_filter_remains_limited_to_umounted_apps(self) -> None:
        macro = DEF[DEF.index("#define SUSFS_IS_INODE_SUS_MAP"):DEF.index("#define SUSFS_IS_INODE_OPEN_REDIRECT_WITHOUT_UID_CHECK")]
        self.assertIn("susfs_is_current_proc_umounted_app()", macro)

    def test_proc_maps_and_smaps_use_the_shared_filter(self) -> None:
        self.assertGreaterEqual(MMU.count("SUSFS_IS_INODE_SUS_MAP"), 3)
        self.assertIn("if (SUSFS_IS_INODE_SUS_MAP(inode))", MMU)


if __name__ == "__main__":
    unittest.main(verbosity=2)

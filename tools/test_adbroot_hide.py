#!/usr/bin/env python3
"""Keep adbroot hidden consistently across selinuxfs and attr/current."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "KernelSU/feature/selinux_hide/selinux_hide_auto.c"
REFERENCE = "Mohithash/kernel_xiaomi_sm8635@4f00f1dc16f67fc60bedcfa95ee8d5b36d1078b9"


class AdbrootHideTest(unittest.TestCase):
    def require_tokens(self, text: str, tokens: tuple[str, ...]) -> None:
        self.assertEqual([], [token for token in tokens if token not in text])

    def test_all_adbd_adbroot_access_permissions_are_masked(self) -> None:
        text = SOURCE.read_text()
        start = text.index("static void ksu_mask_adbroot_access")
        body = text[start:text.index("static ssize_t my_write_access", start)]
        for token in (
            'strcmp(scon, "u:r:adbd:s0")',
            'strcmp(tcon, "u:r:adbroot:s0")',
            "avd->allowed = 0",
        ):
            self.require_tokens(body, (token,))
        self.assertFalse("tclass != SECCLASS_BINDER" in body, "unexpected binder-class gate")

    def test_class_zero_adbroot_self_query_returns_einval(self) -> None:
        text = SOURCE.read_text()
        start = text.index("static ssize_t my_write_access")
        body = text[start:text.index("out:\n    kfree(tcon);", start)]
        self.require_tokens(body, ("tclass == 0", 'strcmp(scon, "u:r:adbroot:s0")', 'strcmp(tcon, "u:r:adbroot:s0")', "length = -EINVAL", "goto out"))
        self.assertLess(body.index("tclass == 0"), body.index("ksu_security_compute_av_user"))

    def test_mask_runs_after_backup_query_and_before_response(self) -> None:
        text = SOURCE.read_text()
        call = "ksu_mask_adbroot_access(scon, tcon, tclass, &avd);"
        self.require_tokens(text, (call,))
        self.assertLess(text.index("#endif", text.index("ksu_security_compute_av_user")), text.index(call))
        self.assertLess(text.index(call), text.index("avd.seqno = 1;", text.index(call)))
        self.assertLess(text.index(call), text.index("length = scnprintf", text.index(call)))

    def test_adbroot_context_is_rejected_before_backup_lookup(self) -> None:
        text = SOURCE.read_text()
        start = text.index("static ssize_t my_write_context")
        body = text[start:text.index("static void ksu_mask_adbroot_access", start)]
        call = "ksu_is_adbroot_context(buf, size)"
        self.require_tokens(body, (call,))
        self.assertLess(body.index(call), body.index("ksu_avc_has_perm_compat"))
        self.require_tokens(body, ("return -EINVAL",))

    def test_adbroot_attr_current_is_rejected_before_live_lookup(self) -> None:
        text = SOURCE.read_text()
        start = text.index("int __nocfi ksu_handle_selinux_setprocattr")
        body = text[start:text.index("call_orig:", start)]
        call = "ksu_is_adbroot_context(value, size)"
        self.require_tokens(body, (call,))
        self.assertLess(body.index(call), body.index("security_context_to_sid_live"))
        self.require_tokens(body, ("return -EINVAL",))

    def test_context_match_is_length_bounded(self) -> None:
        text = SOURCE.read_text()
        start = text.index("static bool ksu_is_adbroot_context")
        body = text[start:text.index("static ssize_t my_write_context", start)]
        self.require_tokens(body, ("const char *scontext", "size_t size", "memcmp"))
        self.assertFalse("strcmp(scontext" in body, "unbounded raw context compare")

    def test_reference_is_recorded(self) -> None:
        upstream = (ROOT / "KernelSU/UPSTREAM").read_text()
        self.assertIn(REFERENCE, upstream)


if __name__ == "__main__":
    unittest.main()

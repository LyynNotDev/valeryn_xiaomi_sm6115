#!/usr/bin/env python3
"""Regression checks for built-in abstract AF_UNIX hiding on legacy BakaSU."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SUSFS = ROOT / "fs/susfs.c"
SOCKET = ROOT / "net/socket.c"
KCONFIG = ROOT / "KernelSU/Kconfig"
FRAGMENT = ROOT / "arch/arm64/configs/vendor/xiaomi/chime.config"


class SusUnixTest(unittest.TestCase):
    def require_tokens(self, text: str, tokens: tuple[str, ...]) -> None:
        self.assertEqual([], [token for token in tokens if token not in text])

    def test_feature_is_enabled_for_chime(self) -> None:
        missing = []
        if "config KSU_SUSFS_SUS_UNIX" not in KCONFIG.read_text():
            missing.append("KernelSU/Kconfig:KSU_SUSFS_SUS_UNIX")
        if "CONFIG_KSU_SUSFS_SUS_UNIX=y" not in FRAGMENT.read_text():
            missing.append("chime.config:CONFIG_KSU_SUSFS_SUS_UNIX=y")
        self.assertEqual([], missing)

    def test_inline_connect_hook_covers_native_and_compat(self) -> None:
        text = SOCKET.read_text()
        call = "susfs_sus_unix_check(sock, uservaddr, addrlen)"
        self.require_tokens(text, (call,))
        self.assertLess(text.index("sockfd_lookup_light(fd", text.index("int __sys_connect")), text.index(call))
        self.assertLess(text.index(call), text.index("move_addr_to_kernel", text.index(call)))
        self.require_tokens(text, ("goto out_put",))

    def test_only_umounted_apps_get_no_such_listener(self) -> None:
        text = SUSFS.read_text()
        start = text.index("int susfs_sus_unix_check")
        body = text[start:text.index("/* get susfs enabled features */", start)]
        for token in (
            "susfs_is_current_proc_umounted_app()",
            "sun.sun_family != AF_UNIX",
            "sun.sun_path[0] != '\\0'",
            "sus_unix_name_hidden",
            "return -ECONNREFUSED",
        ):
            self.require_tokens(body, (token,))

    def test_proc_control_uses_legacy_file_operations(self) -> None:
        text = SUSFS.read_text()
        self.require_tokens(text, (
            "static const struct file_operations sus_unix_proc_ops",
            ".open = sus_unix_open",
            ".read = seq_read",
            ".write = sus_unix_write",
            ".llseek = seq_lseek",
            ".release = single_release",
        ))
        self.assertFalse("struct proc_ops" in text, "proc_ops is unavailable on this 4.19 tree")

    def test_proc_control_is_bounded_and_root_only(self) -> None:
        text = SUSFS.read_text()
        for token in (
            'proc_create("susfs_unix"',
            "capable(CAP_SYS_ADMIN)",
            '"add "',
            '"del "',
            '"clear"',
            "SUS_UNIX_MAX",
            "hook=1,",
        ):
            self.require_tokens(text, (token,))
        self.require_tokens(text, ("CONFIG_KSU_SUSFS_SUS_UNIX\\n",))


if __name__ == "__main__":
    unittest.main()

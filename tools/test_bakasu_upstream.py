#!/usr/bin/env python3
"""Guard the isolated BakaSU + SUSFS + NoMount spike for chime 4.19."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = Path("/home/agentuser/kernel-refs/bakasu-upstream")
EXPECTED_COMMIT = "5a0e8dd6cbfe62690d8060a3c3e98d35fe686eac"
EXPECTED_VERSION = "35341"
LOCAL_BUILD_FILES = {
    Path("Kbuild"),
    Path("tools/code_generation/preinit_runner/preinit_runner.mk"),
}
UPSTREAM_NON_RUNTIME_FILES = {Path(".clangd.example")}
UPSTREAM_NON_RUNTIME_DIRS = {".vscode"}
LOCAL_FEATURE_FILES = {
    Path("Kconfig"),
    Path("feature/selinux_hide/selinux_hide_auto.c"),
    Path("manager/manager_sign.h"),
    Path("manager/apk_sign.c"),
}
SUSFS_FEATURES = (
    "SUS_PATH", "SUS_MOUNT", "SUS_KSTAT", "SPOOF_UNAME", "ENABLE_LOG",
    "HIDE_KSU_SUSFS_SYMBOLS", "SPOOF_CMDLINE_OR_BOOTCONFIG",
    "OPEN_REDIRECT", "SUS_MAP", "PRIORITY_UID_FILTER",
)


class BakaSUSpikeTest(unittest.TestCase):
    def test_reference_is_pinned_main(self) -> None:
        self.assertEqual(
            EXPECTED_COMMIT,
            subprocess.check_output(
                ["git", "-C", str(REFERENCE), "rev-parse", "HEAD"], text=True
            ).strip(),
        )
        self.assertEqual(
            "main",
            subprocess.check_output(
                ["git", "-C", str(REFERENCE), "branch", "--show-current"], text=True
            ).strip(),
        )

    def test_vendored_driver_matches_upstream_except_version_pinning(self) -> None:
        mismatches = []
        for source in (REFERENCE / "kernel").rglob("*"):
            if not source.is_file():
                continue
            relative = source.relative_to(REFERENCE / "kernel")
            if relative in LOCAL_BUILD_FILES or relative in UPSTREAM_NON_RUNTIME_FILES or relative in LOCAL_FEATURE_FILES:
                continue
            if relative.parts and relative.parts[0] in UPSTREAM_NON_RUNTIME_DIRS:
                continue
            actual = ROOT / "KernelSU" / relative
            if not actual.is_file() or actual.read_bytes() != source.read_bytes():
                mismatches.append(str(relative))
        self.assertEqual([], mismatches)

    def test_vendored_uapi_matches_upstream(self) -> None:
        mismatches = []
        for source in (REFERENCE / "uapi").rglob("*"):
            if not source.is_file():
                continue
            relative = source.relative_to(REFERENCE / "uapi")
            actual = ROOT / "KernelSU/uapi" / relative
            if not actual.is_file() or actual.read_bytes() != source.read_bytes():
                mismatches.append(str(relative))
        self.assertEqual([], mismatches)
        self.assertIn(
            "KERNEL_SU_UAPI_VERSION",
            (ROOT / "KernelSU/uapi/supercall.h").read_text(),
        )

    def test_driver_version_is_pinned_not_inherited_from_chime_git(self) -> None:
        kbuild = (ROOT / "KernelSU/Kbuild").read_text()
        self.assertIn(f"KSU_VERSION := {EXPECTED_VERSION}", kbuild)
        self.assertIn(f"KSU_COMMIT_SHA := {EXPECTED_COMMIT[:8]}", kbuild)
        self.assertIn("KSU_TAG_NAME := v4.2.0-rc3", kbuild)
        upstream = (ROOT / "KernelSU/UPSTREAM").read_text()
        self.assertIn(EXPECTED_COMMIT, upstream)

    def test_original_types_compat_advances_and_publishes_snapshot(self) -> None:
        source = (ROOT / "KernelSU/selinux/sepolicy.c").read_text()
        signature = "bool ksu_advance_original_types(struct policydb *db, struct policydb *old_db"
        start = source.index(signature)
        body = source[start:source.index("\n}", start) + 2]
        self.assertIn("ksu_advance_original_symbols(db, old_db, old_policy_generation, policy_generation)", body)
        self.assertIn("if (symbols == NULL)", body)
        self.assertIn("return false;", body)
        self.assertIn("ksu_publish_original_symbols(symbols);", body)
        self.assertIn("return true;", body)

    def test_preinit_runner_include_covers_vendored_uapi(self) -> None:
        makefile = (
            ROOT / "KernelSU/tools/code_generation/preinit_runner/preinit_runner.mk"
        ).read_text()
        self.assertIn("-I$(KSU_SRC)/include", makefile)
        self.assertIn("-I$(KSU_SRC)", makefile)  # vendored uapi/ layout
        self.assertTrue((ROOT / "KernelSU/uapi/supercall.h").is_file())

    def test_full_config_preserves_chime_susfs_and_nomount_preferences(self) -> None:
        config = (
            ROOT / "arch/arm64/configs/vendor/xiaomi/chime.config"
        ).read_text().splitlines()
        self.assertIn("CONFIG_KSU=y", config)
        self.assertIn("CONFIG_KSU_SUSFS=y", config)
        self.assertIn("CONFIG_KSU_MULTI_MANAGER_SUPPORT=y", config)
        self.assertIn("CONFIG_NOMOUNT=y", config)
        for feature in SUSFS_FEATURES:
            with self.subTest(feature=feature):
                self.assertIn(f"CONFIG_KSU_SUSFS_{feature}=y", config)
        self.assertNotIn("CONFIG_KSU_MANUAL_HOOK=y", config)
        self.assertNotIn("CONFIG_KSU_TAMPER_SYSCALL_TABLE=y", config)

    def test_build_script_checks_full_feature_options(self) -> None:
        script = (ROOT / "build-chime.sh").read_text()
        self.assertIn("CONFIG_KSU_SUSFS=y", script)
        self.assertIn("CONFIG_KSU_MULTI_MANAGER_SUPPORT=y", script)
        self.assertIn("CONFIG_KSU_SUSFS_SUS_PATH=y", script)
        self.assertIn("CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=y", script)
        self.assertIn("CONFIG_NOMOUNT=y", script)
        self.assertNotIn("CONFIG_KSU_TAMPER_SYSCALL_TABLE=y", script)

    def test_ksu_domain_bridge_has_exactly_one_owner(self) -> None:
        definition = "bool susfs_is_current_ksu_domain(void)\n{"
        susfs = (ROOT / "fs/susfs.c").read_text()
        bakasu = (ROOT / "KernelSU/selinux/selinux.c").read_text()
        self.assertEqual(1, susfs.count(definition) + bakasu.count(definition))
        self.assertNotIn("SUSFS root-domain bridge for backslashxx", susfs)
        self.assertIn(definition, bakasu)

    def test_execve_sucompat_else_belongs_to_decryption_check(self) -> None:
        source = (ROOT / "fs/exec.c").read_text()
        expected = """\tif (static_branch_likely(&ksu_su_compat_enabled)) {
\t\tif (static_branch_unlikely(&susfs_is_sdcard_android_data_not_decrypted)) {
\t\t\tis_su_session = !ksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);
\t\t} else {
\t\t\tis_su_session = !ksu_handle_execveat_sucompat(&fd, &filename, &argv, &envp, &flags);
\t\t}
\t}"""
        self.assertTrue(expected in source, "decrypted-state else must call sucompat inside the enabled branch")
        wrong_outer_else = """\t\t\tis_su_session = !ksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);
\t} else {
\t\tis_su_session = !ksu_handle_execveat_sucompat"""
        self.assertNotIn(wrong_outer_else, source, "sucompat must not be attached to the disabled outer branch")

    def test_required_susfs_inline_hooks_are_wired(self) -> None:
        required = {
            "fs/exec.c": ("is_su_session", "ksu_handle_execveat_sucompat"),
            "fs/open.c": ("ksu_handle_faccessat(&dfd, &fname, &mode, NULL)",),
            "fs/read_write.c": ("ksu_handle_sys_read(fd, &buf, &count)",),
            "fs/stat.c": (
                "ksu_handle_stat(&dfd, &fname, &flags)",
                "ksu_handle_vfs_fstat(fd, &stat->size)",
            ),
            "drivers/input/input.c": (
                "ksu_handle_input_handle_event(&type, &code, &value)",
            ),
            "kernel/sys.c": ("ksu_handle_setresuid(ruid, euid, suid)",),
            "kernel/reboot.c": ("system_state == SYSTEM_RUNNING",),
        }
        for name, snippets in required.items():
            text = (ROOT / name).read_text()
            self.assertIn("CONFIG_KSU_SUSFS", text, name)
            for snippet in snippets:
                with self.subTest(file=name, snippet=snippet):
                    self.assertIn(snippet, text)



class ManagerAllowlistTest(unittest.TestCase):
    """Guards for the extra manager signatures added on top of upstream."""

    def test_mambosu_is_a_named_entry(self) -> None:
        sign_h = (ROOT / "KernelSU/manager/manager_sign.h").read_text()
        self.assertIn("#define EXPECTED_SIZE_MAMBOSU 0x384", sign_h)
        self.assertIn(
            '#define EXPECTED_HASH_MAMBOSU "a9462b8b98ea1ca7901b0cbdcebfaa35f0aa95e51b01d66e6b6d2c81b97746d8"',
            sign_h,
        )
        apk_c = (ROOT / "KernelSU/manager/apk_sign.c").read_text()
        self.assertIn("{ EXPECTED_SIZE_MAMBOSU, EXPECTED_HASH_MAMBOSU }", apk_c)

    def test_baka_su_stays_the_first_allowlist_entry(self) -> None:
        apk_c = (ROOT / "KernelSU/manager/apk_sign.c").read_text()
        first = apk_c.index("apk_sign_keys[] = {")
        self.assertLess(
            apk_c.index("EXPECTED_SIZE_BAKASU", first),
            apk_c.index("EXPECTED_SIZE_OFFICIAL", first),
        )

    def test_pr_build_slot_stays_unused(self) -> None:
        # Occupying the PR-build slot makes the kernel advertise
        # KSU_GET_INFO_FLAG_PR_BUILD, which managers render as a debug banner.
        build = (ROOT / "build-chime.sh").read_text()
        self.assertNotIn("KSU_EXPECTED_PR_BUILD_SIZE", build)
        self.assertNotIn("KSU_EXPECTED_PR_BUILD_HASH", build)

    def test_fina_su_uses_the_plain_custom_slot(self) -> None:
        build = (ROOT / "build-chime.sh").read_text()
        self.assertIn('export KSU_EXPECTED_SIZE="${KSU_EXPECTED_SIZE:-0x2cc}"', build)
        self.assertIn("2d89b50aaf1db013c2b6738f973f48b62ea21a3a8d7216bfec3521065d448458", build)


if __name__ == "__main__":
    unittest.main()

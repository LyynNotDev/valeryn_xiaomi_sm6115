#!/usr/bin/env python3
"""Guard the SDE dim-layer conditional-clear port (status bar flicker fix)."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LM_C = ROOT / "techpack/display/msm/sde/sde_hw_lm.c"
LM_H = ROOT / "techpack/display/msm/sde/sde_hw_lm.h"


class DimLayerClearTest(unittest.TestCase):
    def test_clear_dim_layer_is_conditional(self) -> None:
        source = LM_C.read_text()
        start = source.index("static void sde_hw_lm_clear_dim_layer(struct sde_hw_mixer *ctx)")
        body = source[start:source.index("\n}\n", start)]
        self.assertIn("if (!ctx->dim.enabled)", body,
                      "clear must be skipped when no dim layer was applied")
        self.assertIn("ctx->dim.enabled = false;", body)
        self.assertIn("if (!ctx->dim.stage[i])", body,
                      "clear must skip blend stages without a dim layer")
        self.assertIn("ctx->dim.stage[i] = false;", body)

    def test_setup_dim_layer_tracks_state(self) -> None:
        source = LM_C.read_text()
        start = source.index("static void sde_hw_lm_setup_dim_layer(struct sde_hw_mixer *ctx,")
        body = source[start:source.index("\n}\n", start)]
        self.assertIn("ctx->dim.enabled = true;", body)
        self.assertIn("ctx->dim.stage[dim_layer->stage] = true;", body)
        # state tracking happens before the register writes it guards
        self.assertLess(body.index("ctx->dim.enabled = true;"),
                        body.index("LM_BLEND0_OP + stage_off, val);"))

    def test_mixer_state_storage_exists(self) -> None:
        header = LM_H.read_text()
        self.assertIn("bool enabled;", header)
        self.assertIn("bool stage[SDE_STAGE_MAX];", header)

    def test_display_area_scope_is_limited(self) -> None:
        diff = subprocess.check_output(
            ["git", "-C", str(ROOT), "diff", "--", "techpack/display"],
            text=True)
        touched = set()
        for line in diff.splitlines():
            if line.startswith("diff --git "):
                touched.add(line.split(" b/")[-1])
        self.assertEqual(
            {"techpack/display/msm/sde/sde_hw_lm.c", "techpack/display/msm/sde/sde_hw_lm.h"},
            touched,
            "the port must stay inside sde_hw_lm only")


if __name__ == "__main__":
    unittest.main()

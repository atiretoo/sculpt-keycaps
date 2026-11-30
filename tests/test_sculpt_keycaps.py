"""Regression tests for Sculpt_keycaps_v2.

The suite intentionally uses low slice counts (``n=8``) and the CLI's
``draft`` quality preset so the full run stays fast.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "Sculpt_keycaps_v2.py"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import Sculpt_keycaps_v2 as sculpt  # noqa: E402


def _zmin(workplane: cq.Workplane) -> float:
    solids = workplane.solids().vals()
    return min(s.BoundingBox().zmin for s in solids)


class SculptKeycapsTests(unittest.TestCase):

    def test_single_keycap_with_supports(self):
        solids = sculpt.build_keycap(
            n=8,
            homing_bump=True,
            inner_label="A1",
            include_supports=True,
        )

        self.assertGreater(len(solids), 0)
        for solid in solids:
            self.assertTrue(solid.isValid())
        self.assertGreater(sum(s.Volume() for s in solids), 0.0)

        # Mirror the seating performed by build_test_keycap and confirm the
        # print supports are shifted so the part rests on z = 0.
        kc = sculpt.KeycapConfig(slices=8)
        seated = sculpt.build_test_keycap(kc, include_supports=True)
        seated_solids = seated.solids().vals()
        self.assertGreater(len(seated_solids), 0)
        for solid in seated_solids:
            self.assertTrue(solid.isValid())

        min_z = _zmin(seated)
        self.assertGreaterEqual(min_z, -0.001)
        self.assertAlmostEqual(min_z, 0.0, places=2)

    def test_single_keycap_fdm_no_supports(self):
        solids = sculpt.build_keycap(
            n=8,
            homing_bump=True,
            inner_label="A1",
            include_supports=False,
        )

        self.assertEqual(len(solids), 1)
        self.assertTrue(solids[0].isValid())
        self.assertGreater(solids[0].Volume(), 0.0)

        kc = sculpt.KeycapConfig(slices=8)
        seated = sculpt.build_test_keycap(kc, include_supports=False)
        seated_solids = seated.solids().vals()
        self.assertEqual(len(seated_solids), 1)
        self.assertTrue(seated_solids[0].isValid())

        min_z = _zmin(seated)
        self.assertGreaterEqual(min_z, -0.001)
        self.assertAlmostEqual(min_z, 0.0, places=2)

    def test_make_rounded_rect_wire_zero_margin(self):
        wire = sculpt.make_rounded_rect_wire(10.0, 10.0, 5.0)

        self.assertIsInstance(wire, cq.Wire)
        self.assertTrue(wire.isValid())
        self.assertTrue(wire.Closed())

    def test_empty_layout_returns_empty_workplane(self):
        original_key_height = sculpt.KEY_HEIGHT
        original_thumb_heights = sculpt.THUMB_HEIGHTS
        try:
            zero_key_height = [
                [0.0 for _ in range(sculpt.LAYOUT_COLUMNS)]
                for _ in range(sculpt.LAYOUT_ROWS)
            ]
            zero_thumb_heights = (0.0, 0.0, 0.0, 0.0)
            sculpt.KEY_HEIGHT = zero_key_height
            sculpt.THUMB_HEIGHTS = zero_thumb_heights

            # LayoutConfig stores thumb heights at construction time, so build
            # a temporary config matching the temporarily zeroed globals.
            lc = sculpt.LayoutConfig(thumb_heights=zero_thumb_heights)
            result = sculpt.build_layout(
                sidemask=1,
                include_fn=False,
                key_height=zero_key_height,
                lc=lc,
            )
        finally:
            sculpt.KEY_HEIGHT = original_key_height
            sculpt.THUMB_HEIGHTS = original_thumb_heights

        self.assertIsInstance(result, cq.Workplane)
        self.assertEqual(len(result.solids().vals()), 0)

    def test_cli_fdm_step_export(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "test.step"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--mode",
                    "single",
                    "--quality",
                    "draft",
                    "--fdm",
                    "--output",
                    str(output),
                ],
                check=True,
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=180,
            )

            self.assertTrue(output.exists())
            self.assertGreater(output.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()

"""Every recipe is complete: its pipeline files and OSM snapshot match their hashes, and it assembles."""
import json
import tempfile
import unittest
from pathlib import Path

from brick import recipe


class Recipes(unittest.TestCase):
    def test_seven_landmarks(self):
        self.assertGreaterEqual(len(recipe.names()), 7)

    def test_fields(self):
        for s in recipe.names():
            r = recipe.load(s)
            for key in ("pipeline", "data", "stages", "reference", "environment", "verified"):
                self.assertIn(key, r, s)
            self.assertIn("model.npz", r["reference"], s)
            self.assertTrue(any("stylize" in (st["cmd"] or "") or st["name"] == "stylize" for st in r["stages"]), s)
            self.assertTrue(set(r.get("verify") or ["stylize", "bricks"]) <= {st["name"] for st in r["stages"]}, s)
            self.assertTrue((recipe.ROOT / r["environment"]["requirements"]).exists(), s)

    def test_assemble_matches_hashes(self):
        for s in recipe.names():
            with tempfile.TemporaryDirectory() as t:
                d = recipe.assemble(s, Path(t) / s)
                r = recipe.load(s)
                for name, e in r["pipeline"].items():
                    self.assertEqual(recipe.sha256(d / "pipeline" / name), e["sha256"], f"{s}/{name}")
                cfg = json.loads((d / "pipeline" / "config.json").read_text())
                self.assertIsInstance(cfg, dict)

    def test_tampered_file_is_refused(self):
        s = "Unteres_Schloss_Siegen"
        r = recipe.load(s)
        r["pipeline"]["stylize.py"]["sha256"] = "0" * 64
        orig = recipe.load
        recipe.load = lambda slug: r
        try:
            with tempfile.TemporaryDirectory() as t, self.assertRaises(recipe.RecipeError):
                recipe.assemble(s, t)
        finally:
            recipe.load = orig


if __name__ == "__main__":
    unittest.main()

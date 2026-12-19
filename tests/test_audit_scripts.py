import importlib.util, unittest
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]

def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

m06 = load("m06", "socioambiental/06_baselines_block_bootstrap.py")
m07 = load("m07", "socioambiental/07_justice_checks.py")

class TestBaselines06(unittest.TestCase):
    def test_capture_ceiling_saturated(self):
        y = np.array([1]*9 + [0])          # prevalence .9, budget 30%
        s = np.arange(10, 0, -1, dtype=float)  # events ranked first
        self.assertAlmostEqual(m06.ceiling(y), 3/9)
        self.assertAlmostEqual(m06.capture(y, s), 3/9)  # oracle ranking reaches the ceiling
    def test_capture_norm_random_is_zero(self):
        y = np.array([0,1]*50); s = np.random.default_rng(0).random(100)
        mt = m06.metrics(y, s)
        self.assertTrue(-0.6 < mt["capture_norm"] < 0.6)
        self.assertAlmostEqual(mt["ceiling30"], 0.6)
    def test_signed_score_direction_from_train(self):
        tr = pd.DataFrame({"x":[1,2,3,4], "y":[0,0,1,1]})
        te = pd.DataFrame({"x":[10.0, np.nan]})
        out = m06.signed_score(tr, te, "x")
        self.assertGreater(out[0], out[1])  # positive direction, NaN filled with train median

class TestJustice07(unittest.TestCase):
    def frame(self):
        rng = np.random.default_rng(0); rows=[]
        for body in ["a","b"]:
            for st in range(6):
                for _ in range(10):
                    rows.append(dict(body=body, station=f"{body}{st}", y=int(rng.random()<.4),
                                     p=rng.random(), V=st/5))
        return pd.DataFrame(rows)
    def test_alloc_budget_within_body(self):
        g = self.frame(); sel = m07.alloc(g, .75, g.V)
        for _, idx in g.groupby("body").indices.items():
            self.assertEqual(sel[idx].sum(), 18)  # ceil(.3*60)
    def test_alpha1_ignores_v(self):
        g = self.frame()
        self.assertTrue((m07.alloc(g, 1.0, g.V) == m07.alloc(g, 1.0, -g.V)).all())
    def test_tercile_capture_bounds(self):
        g = self.frame(); terc = pd.qcut(g.V.rank(method="first"), 3, labels=["low","middle","high"])
        out, overall = m07.tercile_capture(g, m07.alloc(g, .75, g.V), terc)
        self.assertTrue(all(0 <= v <= 1 for v in out.values())); self.assertTrue(0 <= overall <= 1)
if __name__ == "__main__":
    unittest.main()

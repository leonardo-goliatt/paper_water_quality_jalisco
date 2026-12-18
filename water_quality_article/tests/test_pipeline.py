import unittest
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
from waterml.data import read_data, feature_matrix,CORE,FILES
from waterml.splits import outer_splits,assert_outer,calibration_split
from waterml.models import (gmr_predict,threshold_for_sensitivity,conformal_radius,
                             probability_calibration,entropy)
from waterml.adaptation import intercept_fit
from waterml.budget import quotas,chosen

CFG=json.loads((Path(__file__).resolve().parents[1]/"configs/smoke.json").read_text())

class TestMath(unittest.TestCase):
    def test_analytic_gmr(self):
        # Single Gaussian: conditional y|x=1 has mean 0.5, variance .75.
        g=SimpleNamespace(weights_=np.array([1.]),means_=np.array([[0.,0.]]),
                           covariances_=np.array([[[1.,.5],[.5,1.]]]))
        r=gmr_predict(g,np.array([[1.]]),0.,1.,10**.5)
        self.assertAlmostEqual(r["p"][0],.5,places=6)
        self.assertAlmostEqual(r["reg"][0],.5,places=6)
        self.assertAlmostEqual(r["pred_sd"][0],np.sqrt(.75),places=6)
        self.assertLess(r["native_lo"][0],.5);self.assertGreater(r["native_hi"][0],.5)

    def test_conformal(self):
        y=np.arange(19);p=np.zeros(19)
        self.assertEqual(conformal_radius(y,p,.9),17)
        self.assertTrue(np.isinf(conformal_radius(np.array([0.]),np.array([0.]),.9)))

    def test_threshold(self):
        y=np.array([0,1,1,1,1]);p=np.array([.2,.1,.2,.3,.4])
        t=threshold_for_sensitivity(y,p,.75)
        self.assertEqual(t,.2)
        self.assertEqual(((p>=t)&(y==1)).sum(),3)

    def test_identity_calibration_one_class(self):
        p=np.array([.2,.6]);a,b,m,*_=probability_calibration(p,np.array([1,1]),p)
        self.assertEqual(m,"identity");np.testing.assert_equal(b,p)

    def test_intercept(self):
        self.assertGreater(intercept_fit(np.array([.2,.2,.2]),np.ones(3)),0)
        self.assertLess(intercept_fit(np.array([.8,.8,.8]),np.zeros(3)),0)

    def test_quota_exact(self):
        groups=[np.arange(3),np.arange(3,10),np.arange(10,11)]
        q=quotas(groups,.5,42)
        self.assertEqual(int(q.sum()),round(11*.5))
        self.assertTrue((q<=np.array([3,7,1])).all())

    def test_budget_selects_unique(self):
        n=14;ids=np.arange(n);p=np.linspace(.01,.99,n)
        for strategy in ("random","risk","uncertainty","hybrid"):
            chosen_ids=chosen(ids,7,p,entropy(p),np.zeros(n,bool),strategy,np.random.default_rng(42))
            self.assertEqual(len(chosen_ids),7)
            self.assertEqual(len(np.unique(chosen_ids)),7)
        np.testing.assert_array_equal(np.sort(chosen(ids,2,p,entropy(p),np.zeros(n,bool),"risk",np.random.default_rng(42))),[12,13])

class TestInputs(unittest.TestCase):
    def fixture(self,path):
        rng=np.random.default_rng(42)
        # completely synthetic data, not an example of environmental concentrations.
        for i,(b,fn) in enumerate(list(FILES.items())[:4]):
            rows=[]
            for date in pd.date_range("2020-01-01","2022-12-01",freq="MS"):
                for j in range(2):
                    p=7+rng.normal(0,.3);cf=10**(3+2*(j==1)+rng.normal(0,.2))
                    rows.append({"Temperatura":20+rng.normal(),"pH":p,"Oxígeno disuelto":7+rng.normal(),
                                 "Conductividad":450+rng.normal(0,30),"Turbiedad":20,
                                 "Coliformes fecales":cf,"fecha":date.date(),"est":f"S{j}"})
            rows[0]["pH"]=848
            pd.DataFrame(rows).to_csv(path/fn,index=False)

    def test_data_and_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=root/"raw";raw.mkdir()
            self.fixture(raw);d=read_data(raw,root/"audit")
            self.assertEqual(len(d),4*(36*2-1))
            self.assertEqual(d.station.nunique(),8)
            self.assertTrue(np.isfinite(feature_matrix(d,CORE)).all())
            self.assertEqual(len(pd.read_csv(root/"audit/flagged_values.csv")),4)
            for sch,fold,tr,te in outer_splits(d,CFG,["random","station","campaign","temporal","body","body_time"]):
                assert_outer(d,sch,tr,te)
                f,c=calibration_split(d,tr,sch,CFG)
                self.assertFalse(set(f)&set(c))
                self.assertFalse(set(te)&(set(f)|set(c)))
                if sch in ("body_time","temporal"):
                    self.assertLess(d.date.iloc[f].max(),d.date.iloc[c].min())

    def test_duplicates_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=root/"raw";raw.mkdir();self.fixture(raw)
            f=raw/FILES["santiago"];x=pd.read_csv(f)
            pd.concat([x,x.iloc[:1]],ignore_index=True).to_csv(f,index=False)
            with self.assertRaisesRegex(ValueError,"duplicate"):
                read_data(raw,root/"audit")

if __name__=="__main__":unittest.main()

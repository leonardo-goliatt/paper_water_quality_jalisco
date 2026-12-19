"""Run after canonical integration; exercises real-table contract and tampering."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempfile
import unittest
import pandas as pd
from pipeline.paths import TABLE
from pipeline.contract import ContractError, read_official, validate, sidecar
from pipeline.modeling import capture

class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df=read_official(TABLE)
    def test_key_unique(self):
        self.assertFalse(self.df.duplicated(["body","station","date"]).any())
    def test_missing_outcome(self):
        self.assertTrue(self.df.y.isna().equals(self.df.cf.isna()))
        d=self.df.copy();d.loc[d.cf.isna(),"y"]=0
        with self.assertRaisesRegex(ContractError,"Outcome inconsistent"): validate(d)
    def test_wrong_schema(self):
        with self.assertRaisesRegex(ContractError,"Missing required columns"): validate(self.df.drop(columns="cf"))
    def test_duplicate_keys(self):
        d=pd.concat([self.df,self.df.iloc[[0]]],ignore_index=True)
        with self.assertRaisesRegex(ContractError,"duplicate"): validate(d)
    def test_tampered_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"table.csv"; p.write_bytes(TABLE.read_bytes()+b"\n")
            sidecar(p).write_bytes(sidecar(TABLE).read_bytes())
            with self.assertRaisesRegex(ContractError,"hash mismatch"): read_official(p)
    def test_capture_ties(self):
        self.assertAlmostEqual(capture([1,0,1,0],[.5,.5,.5,.5],.25),.25)
if __name__=='__main__': unittest.main(verbosity=2)

import json,os,sys,unittest
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from null_step import audit

class Local(unittest.TestCase):
    def setUp(self):
        self.v=np.arange(30,dtype=float).reshape(-1,3)
        self.change=self.v.copy()
        self.change[5,0]+=.15
        self.mask=np.arange(10)<5

    def runcheck(self,**changes):
        data=dict(start=self.v,zero=self.v,edited=self.change,protected=self.mask,mm=10.,noise_mm=0.)
        data.update(changes)
        return audit(**data)

    def test_positive_and_units(self):
        rec=self.runcheck()
        self.assertTrue(rec['ok'])
        self.assertEqual(rec['sha256']['start'],rec['sha256']['zero'])
        self.assertAlmostEqual(rec['active']['maximum'],1.5)
        self.assertEqual(rec['active']['index'],5)

    def test_no_shift_during_neutral_edit(self):
        zero=self.v.copy()
        zero[9,1]+=.104
        self.assertEqual(self.runcheck(zero=zero)['errors'],['zero_drift'])
        self.assertEqual(self.runcheck(edited=self.v)['errors'],['no_effect'])

    def test_adjacent_and_no_translation_fitting(self):
        wrong=self.change.copy()
        wrong[2,1]-=.03
        self.assertEqual(self.runcheck(edited=wrong)['errors'],['protected_motion'])
        self.assertEqual(self.runcheck(edited=wrong)['protected']['index'],2)
        self.assertTrue(self.runcheck(edited=wrong,noise_mm=.31)['ok'])
        self.assertFalse(self.runcheck(edited=self.change+1.)['ok'])

    def test_reject_invalid_comparison(self):
        for bad in [dict(edited=self.v[:-1]),dict(zero=self.v+np.nan),dict(protected=self.mask.astype(int)),
                    dict(protected=np.ones(10,bool)),dict(protected=np.zeros(10,bool)),
                    dict(protected=self.mask[:-1]),dict(mm=0.),dict(noise_mm=-1.)]:
            with self.assertRaises(ValueError):self.runcheck(**bad)

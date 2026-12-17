from pathlib import Path
import json,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from detection_check import check,CONDITIONS

class Trial(unittest.TestCase):
    def setUp(self):
        self.data=dict(orders={},targets=dict(size="bigger",control="same"),reports=[],primary="size",control="control")
        for name in CONDITIONS:
            rows={}
            for i in range(2):
                code=name+str(i)
                rows[code]=dict(A='bigger',B='smaller')if i==0 else dict(B='bigger',A='smaller')
                self.data['reports'].append(dict(condition=name,packet=code,reviewer='judge_'+code,evidence='arc',scores=dict(size='AB'[i],control='same')))
            self.data['orders'][name]=rows
    def test_ceiling(self):
        r=check(**self.data)
        self.assertTrue(r['extra_guides']['ceiling'])
        self.assertFalse(r['extra_guides']['advantage_observed'])
    def test_ambiguity_and_control(self):
        for i in (2,3):self.data['reports'][i]['scores']['size']='unsure'
        r=check(**self.data)
        self.assertEqual(r['extra_guides']['increment'],2)
        self.assertTrue(r['extra_guides']['advantage_observed'])
        self.data['reports'][4]['scores']['control']='B'
        r=check(**self.data)
        self.assertEqual(r['extra_guides']['increment'],1)
        self.assertFalse(r['extra_guides']['advantage_observed'])
    def test_missing_and_duplicates(self):
        rows=self.data['reports']
        self.assertEqual(check(**{**self.data,'reports':rows[:-1]})['state'],'pending')
        rows[-1]['reviewer']=rows[1]['reviewer'].upper()
        with self.assertRaises(ValueError):check(**self.data)
    def test_balance_and_answers(self):
        rows=self.data['orders']['guides']
        rows['guides1']=rows['guides0']
        with self.assertRaises(ValueError):check(**self.data)
        self.setUp()
        self.data['reports'][1]['scores'].pop('size')
        with self.assertRaises(ValueError):check(**self.data)

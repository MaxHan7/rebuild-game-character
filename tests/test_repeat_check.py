import unittest,sys,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import repeat_check as rc

class Repeat(unittest.TestCase):
    def setUp(self):
        self.g={'n':{},'p':{}}
        self.answers=[]
        for mode in ['n','p']:
            for k in range(3):
                p=mode+str(k)
                roles=dict.fromkeys("ABC","old")
                if mode=="p":roles['ABC'[k]]='new'
                self.g[mode][p]=roles
                grades={i:dict(volume='pass',closeup='fail') for i in 'ABC'}
                pairs={l:'same' if roles[l[0]]==roles[l[1]] else 'different' for l in ('AB','AC','BC')}
                self.answers.append(dict(packet=p,reviewer="a"+p,grades=grades,pairs=pairs,evidence="corner",preference="tie" if mode=='n' else 'ABC'[k]))
    def test_score(self):
        out=rc.check(self.g,self.answers)['blocks']
        self.assertEqual(out['n']['fully_correct'],3)
        self.assertEqual(out['p']['different_pairs'],6)
        self.assertEqual(out['p']['choice'],{'new':3})
    def test_bad(self):
        self.answers[0]['pairs']['AB']='different'
        self.answers[1]['preference']='B'
        self.answers[2]['grades']['C']['volume']='fail'
        self.answers[4]['pairs']['AB']='same'
        self.answers[5]['pairs']['AB']='unsure'
        o=rc.check(self.g,self.answers)['blocks']
        self.assertEqual(o['n']['false_differences'],1)
        self.assertEqual(o['n']['preferences_on_identical_block'],1)
        self.assertEqual(o['n']['grade_disagreements_on_same'],2)
        self.assertEqual(o['p']['missed_changes'],1)
        self.assertEqual(o['p']['uncertain'],1)
    def test_missing(self):
        self.assertEqual(rc.check(self.g,self.answers[:-1])['state'],'pending')
        for k in ('packet','reviewer'):
            d=copy.deepcopy(self.answers)
            d[1][k]=d[0][k]
            with self.assertRaises(ValueError):rc.check(self.g,d)
    def test_balance(self):
        self.g['p']['p2']=self.g['p']['p1']
        with self.assertRaises(ValueError):rc.check(self.g,self.answers)
    def test_missing_grade(self):
        del self.answers[0]['grades']['C']['volume']
        with self.assertRaises(ValueError):rc.check(self.g,self.answers)
    def test_mixed(self):
        self.answers[-1]['preference']='BC'
        with self.assertRaises(ValueError):rc.check(self.g,self.answers)

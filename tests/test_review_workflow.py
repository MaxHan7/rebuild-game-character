"""Portable comparisons use synthetic PNGs in temporary directories."""
import contextlib
import copy
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'scripts'))
import blind_sets
from compare_pair import compare as pair
from compare_references import compare as references
from review_gate import evaluate


def png(value, width=1):
    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data)))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, 1, 8, 0, 0, 0, 0))
            + chunk(b'tEXt', b'Author\0private')
            + chunk(b'IDAT', zlib.compress(b'\x00' + bytes([value]) * width))
            + chunk(b'IEND', b''))


class Trial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        manifest = {'original': ['one.png', 'two.png'], 'modified': ['three.png', 'four.png']}
        for index, file in enumerate(sum(manifest.values(), [])):
            (self.root / file).write_bytes(png(index))
        self.manifest = self.root / 'manifest.json'
        self.manifest.write_text(json.dumps([manifest]))
        self.key = self.root / 'work/key_sample.json'
        self.build()

    def build(self, count=2):
        self.key.unlink(missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):
            blind_sets.run(self.root, 'sample', self.manifest, count)
        self.records = json.loads(self.key.read_text())
        self.reports = []
        self.trial = dict(round='sample', count=count, role='modified', baseline='original',
                          checks=['identity', 'support', 'volume', 'closeup'],
                          hypothesis='An extra side view resolves the bend.',
                          views=['front', 'side'], known=['front'], held_out=['side'],
                          adjacent=[], auxiliary=['oblique'], axes=['outline', 'tissue'],
                          regression='pass', regression_evidence='No new ridge.',
                          crosscheck='Original drawing and sections agree.', reports=self.reports)
        self.plan = dict(groups=dict(trial=self.trial),
                         comparison=dict(baseline='original', required=['support'],
                                         assembly='pass', adjacent='pass'))
        for i, (code, items) in enumerate(self.records.items()):
            letter = 'A' if items['A']['role'] == 'modified' else 'B'
            scores = {k: dict(identity='pass', support='pass', volume='pass', closeup='fail')
                      for k in 'AB'}
            self.reports.append(dict(packet=code, reviewer='reader' + str(i), scores=scores,
                                     preference=dict(outline=letter, tissue=letter),
                                     evidence='The cheek continues below the eye.'))

    def test_named_guides_have_distinct_hashes(self):
        src=self.root/'test-guide.png'
        src.write_bytes(png(42))
        data=blind_sets.anonymous_png(src)
        guides={'R1.png':blind_sets.digest(data)}
        def check():
            return blind_sets.reveal(self.root,'sample',paired=True,guides=guides)
        for k in self.records:(self.root/'Review'/k/'R1.png').write_bytes(data)
        with self.assertRaises(ValueError):blind_sets.reveal(self.root,'sample',paired=True)
        self.assertEqual(len(check()),2)
        for k in self.records:(self.root/'Review'/k/'R2.png').write_bytes(data)
        with self.assertRaises(ValueError):check()
        guides['R2.png']=guides['R1.png']
        with self.assertRaises(ValueError):check()
        for k in self.records:(self.root/'Review'/k/'R2.png').unlink()
        del guides['R2.png']
        k=next(iter(self.records))
        (self.root/'Review'/k/'R1.png').write_bytes(png(44))
        with self.assertRaises(ValueError):check()
        with self.assertRaises(ValueError):blind_sets.reveal(self.root,'sample',guides=guides)

    def run_pair(self, choose_old=False):
        plan = copy.deepcopy(self.plan)
        for row in plan['groups']['trial']['reports']:
            letter = row['preference']['outline']
            row['preference'] = ('B' if letter == 'A' else 'A') if choose_old else letter
        return pair(self.root, plan, 'trial')

    def arm(self, i, old=False):
        row = self.reports[i]
        letter = row['preference']['outline']
        if old:
            letter = 'B' if letter == 'A' else 'A'
        return row['scores'][letter]

    def assert_blocked(self):
        self.assertEqual(references(self.root, self.plan)['action'], 'diagnosis_only')
        self.assertEqual(self.run_pair()['action'], 'hold')

    def test_local_improvement_does_not_release(self):
        self.assertFalse(evaluate(self.root, self.plan)['accepted'])
        for result in (references(self.root, self.plan), self.run_pair()):
            self.assertEqual(result['action'], 'local_candidate')
            self.assertEqual(result['absolute']['checks']['closeup'], 'fail')
        for i in range(2):
            self.arm(i)['closeup'] = 'pass'
        self.assertTrue(evaluate(self.root, self.plan)['accepted'])

    def test_axes_are_project_specific(self):
        self.trial['checks'] = ['identity', 'closeup']
        self.plan['comparison']['required'] = ['identity']
        for row in self.reports:
            for entry in row['scores'].values():
                del entry['support'], entry['volume']
        for result in (references(self.root, self.plan), self.run_pair()):
            self.assertEqual(result['action'], 'local_candidate')
        self.arm(0)['identity'] = 'fail'
        self.assert_blocked()

    def test_assessed_support_and_volume_must_pass(self):
        for key in ('support', 'volume'):
            for verdict in ('fail', 'unsure'):
                with self.subTest(key=key, verdict=verdict):
                    self.arm(0)[key] = verdict
                    self.assert_blocked()
                    self.arm(0)[key] = 'pass'
        for i in range(2):
            self.arm(i)['volume'] = self.arm(i, old=True)['volume'] = 'fail'
        self.assert_blocked()

    def test_confirmed_closeup_regression(self):
        for i in range(2):
            self.arm(i, old=True)['closeup'] = 'pass'
        self.assertEqual(references(self.root, self.plan)['action'], 'diagnosis_only')
        self.assertEqual(self.run_pair()['action'], 'revert')
        self.arm(0)['closeup'] = 'unsure'
        self.assert_blocked()

    def test_missing_score_or_blank_arm_cannot_pass_or_force_revert(self):
        for i in range(2):
            self.arm(i)['closeup'] = self.arm(i, old=True)['closeup'] = 'pass'
        for old in (True, False):
            for key in ('closeup', 'support', None):
                with self.subTest(old=old, key=key):
                    arm = self.arm(0, old)
                    original = arm.copy()
                    if key:
                        del arm[key]
                    else:
                        arm.clear()
                    self.assertFalse(evaluate(self.root, self.plan)['accepted'])
                    self.assert_blocked()
                    arm.update(original)
        del self.reports[0]['scores']
        self.assert_blocked()

    def test_reviewer_and_packet_reuse(self):
        self.plan['prior_reviewers'] = ['  READER1 ']
        with self.assertRaises(ValueError):
            evaluate(self.root, self.plan)
        del self.plan['prior_reviewers']
        self.reports[1]['reviewer'] = ' reader0 '
        with self.assertRaises(ValueError):
            evaluate(self.root, self.plan)
        self.reports[1].update(reviewer='reader1', packet=self.reports[0]['packet'])
        with self.assertRaises(ValueError):
            evaluate(self.root, self.plan)

    def test_single_reader_or_unfinished_round(self):
        self.reports.pop()
        self.assertEqual(references(self.root, self.plan)['action'], 'pending')
        self.assertEqual(self.run_pair()['action'], 'pending')
        self.build(count=1)
        self.arm(0)['closeup'] = 'pass'
        self.assertFalse(evaluate(self.root, self.plan)['accepted'])
        self.assert_blocked()
        self.assertEqual(self.run_pair(choose_old=True)['action'], 'hold')

    def test_no_held_out_view_or_verification(self):
        for change in (dict(held_out=[], adjacent=['side']), dict(crosscheck=' '),
                       dict(regression='unsure'), dict(regression='fail')):
            with self.subTest(change=change):
                plan = copy.deepcopy(self.plan)
                plan['groups']['trial'].update(change)
                self.assertEqual(references(self.root, plan)['action'], 'diagnosis_only')
        self.trial['auxiliary'] = ['side']
        with self.assertRaises(ValueError):
            references(self.root, self.plan)

    def test_inconclusive_preference_and_adjacent_unknown(self):
        for value in ('tie', 'unsure', None):
            self.reports[0]['preference']['tissue'] = value
            if value is None:
                del self.reports[0]['preference']['tissue']
            self.assertEqual(references(self.root, self.plan)['action'], 'diagnosis_only')
        self.plan['comparison']['adjacent'] = 'unsure'
        self.assertEqual(self.run_pair()['action'], 'hold')

    def test_undeclared_axes_or_wrong_letters(self):
        self.trial['checks'].remove('volume')
        with self.assertRaises(ValueError):
            references(self.root, self.plan)
        self.trial['checks'].append('volume')
        self.reports[0]['scores']['A2'] = dict(volume='fail')
        with self.assertRaises(ValueError):
            evaluate(self.root, self.plan)

    def test_distinct_order_anonymization_and_hash(self):
        codes = list(self.records)
        self.assertEqual(len(set(codes)), 2)
        self.assertNotEqual(self.records[codes[0]]['A']['role'], self.records[codes[1]]['A']['role'])
        folder = self.root / 'Review' / codes[0]
        self.assertNotIn(b'private', (folder / 'A.png').read_bytes())
        (folder / 'A.png').write_bytes((folder / 'B.png').read_bytes())
        with self.assertRaises(ValueError):
            evaluate(self.root, self.plan)

    def test_unbalanced_or_mixed_views(self):
        del self.trial['views']  # Old comparison records have no declared view list.
        for code, records in self.records.items():
            del records['B2']
            (self.root / 'Review' / code / 'B2.png').unlink()
        self.key.write_text(json.dumps(self.records))
        with self.assertRaises(ValueError):
            self.run_pair()
        self.build()
        for records in self.records.values():
            records['A2']['role'] = records['B']['role']
        self.key.write_text(json.dumps(self.records))
        with self.assertRaises(ValueError):
            self.run_pair()

    def test_view_count_and_pixel_dimensions_must_match(self):
        self.trial['views'].append('extra')
        with self.assertRaises(ValueError):
            self.run_pair()
        (self.root / 'one.png').write_bytes(png(1, width=2))
        self.build()
        with self.assertRaises(ValueError):
            self.run_pair()
        with self.assertRaises(ValueError):
            references(self.root, self.plan)

    def test_control_or_numbered_pair_cannot_disappear(self):
        for i, row in enumerate(self.reports):
            self.arm(i)['closeup'] = 'pass'
            old = 'B' if row['preference']['outline'] == 'A' else 'A'
            del row['scores'][old]
            code = row['packet']
            for label in (old, old + '2'):
                del self.records[code][label]
                (self.root / 'Review' / code / (label + '.png')).unlink()
        self.key.write_text(json.dumps(self.records))
        with self.assertRaises(ValueError):
            evaluate(self.root, self.plan)

    def test_duplicate_order_or_changed_image_across_reviewers(self):
        code1, code2 = self.records
        folder = self.root / 'Review' / code2
        self.records[code2] = copy.deepcopy(self.records[code1])
        for label in self.records[code1]:
            file = label + '.png'
            (folder / file).write_bytes((self.root / 'Review' / code1 / file).read_bytes())
        self.key.write_text(json.dumps(self.records))
        with self.assertRaises(ValueError):
            references(self.root, self.plan)
        self.build()
        code = self.reports[0]['packet']
        data = (self.root / 'Review' / code / 'A.png').read_bytes()
        other = (self.root / 'Review' / code / 'A2.png').read_bytes()
        for label, image in [('A', other), ('A2', data)]:
            (self.root / 'Review' / code / (label + '.png')).write_bytes(image)
            self.records[code][label]['sha256'] = blind_sets.digest(image)
        self.key.write_text(json.dumps(self.records))
        with self.assertRaises(ValueError):
            self.run_pair()

    def test_duplicate_views_cannot_stand_in_for_unseen(self):
        (self.root / 'two.png').write_bytes((self.root / 'one.png').read_bytes())
        with self.assertRaises(ValueError):
            blind_sets.prepare(self.manifest)

    def test_duplicate_json_keys_cannot_override_a_grade(self):
        source = self.root / 'invalid.json'
        source.write_text('{"scores":{"A":{"volume":"fail","volume":"pass"}}}')
        with self.assertRaises(ValueError):
            blind_sets.read_json(source)


if __name__ == '__main__':
    unittest.main()

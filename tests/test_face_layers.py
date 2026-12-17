import json
from pathlib import Path
import re
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
from layer_gate import assess


class FaceLayers(unittest.TestCase):
    def setUp(self):
        doc = (SKILL / 'references/face-layers.md').read_text(encoding='utf8')
        self.plan = json.loads(re.search(r'```json\s+(.+?)```', doc, re.S)[1])
        self.metrics = self.plan['comparison']['metrics']

    def action(self, prior='local_candidate'):
        return assess({'action': prior}, self.plan)['action']

    def test_silhouette_wins_but_section_loses(self):
        self.assertEqual(self.action(), 'revert')
        self.metrics['dent_mm']['new'] = 0
        self.assertEqual(self.action(), 'local_candidate')
        for prior in ('hold', 'pending', 'revert'):
            self.assertEqual(self.action(prior), prior)

    def test_noisy_or_missing_evidence(self):
        self.metrics['dent_mm']['new'] = 0
        self.metrics['side_error_px']['new'] = 9.75
        self.assertEqual(self.action(), 'hold')
        self.metrics['side_error_px']['new'] = 5
        del self.metrics['pin_drift_mm']
        self.assertEqual(self.action(), 'hold')

    def test_guard_direction_and_duplicates(self):
        self.metrics['dent_mm']['new'] = 0
        self.metrics['oblique_error_px'].update(best='max', new=4)
        self.assertEqual(self.action(), 'revert')
        self.plan['face_layer']['guards']['held_view'] = 'dent_mm'
        with self.assertRaises(ValueError):
            self.action()

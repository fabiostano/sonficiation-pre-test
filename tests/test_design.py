import json
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from stimulus_test.catalog import ManifestError, load_manifest, validate_audio_files
from stimulus_test.schedule import ORDERS, allocate, generate_schedule


class DesignTests(unittest.TestCase):
    def test_default_allocation_and_replacement(self):
        orders = allocate(36, [], quota=3, rng=random.Random(15))
        self.assertEqual(Counter(orders), dict.fromkeys(ORDERS, 3))
        self.assertEqual(Counter(base for order in orders for base in order), dict.fromkeys(
            ['base_01', 'base_02', 'base_03', 'base_04'], 18))
        released = orders.pop(5)
        self.assertEqual(allocate(1, orders, quota=3), [released])
        with self.assertRaisesRegex(ValueError, 'full'):
            allocate(2, orders, quota=3)

    def test_all_trials_keep_pairs_together_with_two_identical_catches(self):
        manifest = load_manifest()
        for order in ORDERS:
            trials = generate_schedule(manifest, order, rng=random.Random(24))
            self.assertEqual(len(trials), 22)
            for base, block in zip(order, (trials[:11], trials[11:])):
                self.assertEqual({t['base_id'] for t in block}, {base})
                scored = [t for t in block if t['endpoint'] != 'catch']
                self.assertEqual(len(scored), 10)
                for i in range(0, 10, 2):
                    first, second = scored[i:i+2]
                    self.assertEqual(first['characteristic'], second['characteristic'])
                    self.assertEqual(second['trial_index'], first['trial_index'] + 1)
                    self.assertEqual({first['endpoint'], second['endpoint']}, {'low', 'high'})
                catch, = [t for t in block if t['endpoint'] == 'catch']
                self.assertEqual(catch['baseline_audio'], catch['manipulated_audio'])
                self.assertEqual(catch['reference_id'], catch['stimulus_id'])
                self.assertIsNone(catch['main_trial_index'])

    def test_manifest_has_characteristic_references_and_practice(self):
        manifest = load_manifest()
        validate_audio_files(manifest)
        references = {row['characteristic']: row['reference_id'] for row in manifest['stimuli']
                      if row['base_id'] == 'base_01'}
        self.assertNotEqual(references['roughness'], references['pitch'])
        manifest['stimuli'][1]['baseline_audio'] = 'stimuli/incorrect.mp3'
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'manifest.json'
            path.write_text(json.dumps(manifest), encoding='utf-8')
            with self.assertRaisesRegex(ManifestError, 'share a reference'):
                load_manifest(path)

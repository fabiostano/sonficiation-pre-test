import json
import csv
from io import StringIO
import unittest
from collections import Counter
from unittest.mock import patch

from otree.bots.runner import run_all_bots_for_session_config
from otree.database import db
from otree.session import create_session
from starlette.testclient import TestClient

from stimulus_test import Player, custom_export, trial_for, vars_for_admin_report
from stimulus_test.schedule import PAIRS


COLLECTION_CONFIG = dict(pilot=False)
PREVIOUS_WORKSPACE = dict(prolific_completion_code='C1DBVBSS',
                          prolific_equipment_completion_code='C1MP2MZ0')


class FlowTests(unittest.TestCase):
    def setUp(self):
        from otree.asgi import app
        self.client = TestClient(app)

    def create(self, **config):
        return create_session('stimulus_pretest', num_participants=1,
                              modified_session_config_fields={'pilot': True, **config})

    def post(self, response, **data):
        response = self.client.post(response.url, data=data, allow_redirects=True)
        db.expire_all()
        self.assertEqual(response.status_code, 200)
        return response

    def assert_prolific_button(self, response, code):
        url = f'https://app.prolific.com/submissions/complete?cc={code}'
        self.assertIn(f'<a href="{url}" class="btn btn-primary" data-prolific-redirect>Return to Prolific</a>',
                      response.text)
        self.assertEqual(response.text.count('>Return to Prolific</a>'), 1)

    def test_pilot_bots(self):
        with patch('stimulus_test.validate_distinct_audio'):
            # oTree's bot runner creates from the default config. Use an explicit pilot configuration.
            from otree.session import SESSION_CONFIGS_DICT
            config = SESSION_CONFIGS_DICT['pretest_top_up']
            with patch.dict(config, {'pilot': True}):
                run_all_bots_for_session_config('pretest_top_up', 2, None)

    def test_full_flow_refresh_zero_catches_and_exports(self):
        session = self.create(**dict(COLLECTION_CONFIG, **PREVIOUS_WORKSPACE, allocation_cohort='test-full-flow'))
        session_id = session.id
        pp = session.get_participants()[0]
        original = json.dumps(pp.trial_schedule)
        response = self.client.get(f'/InitializeParticipant/{pp.code}?participant_label=prolific-test')
        self.assertIn('/Consent/', str(response.url))
        self.assertIn('Participant information and consent', response.text)
        self.assertNotIn('data-open-privacy', response.text)
        self.assertIn('that I have read and understood the information above, and that I voluntarily agree to take part.', response.text)
        self.assertNotIn('name="hearing_consent"', response.text)
        response = self.post(response, consent='yes')
        self.assertIn('/Welcome/', str(response.url))
        self.assertNotIn('privacy notice', response.text.lower())
        self.assertNotIn('data-open-privacy', response.text)
        self.assertNotIn('name="hearing_consent"', response.text)
        self.assertNotIn('name="hearing_eligible"', response.text)
        self.assertIn('Play Volume check', response.text)
        volume = session.pretest['manifest']['volume_check']['audio']
        self.assertIn(session.pretest['aliases'][volume], response.text)
        response = self.post(response, audio_setup='headphones')
        response = self.post(response)
        self.assertIn('/Practice/', str(response.url))
        rejected = self.post(response, practice_magnitude=150, reference_playbacks=1, comparison_playbacks=0)
        self.assertIn('/Practice/', str(rejected.url))
        response = self.post(rejected, practice_magnitude=150, reference_playbacks=1, comparison_playbacks=1)
        for round_number in range(1, 23):
            self.assertIn('/Magnitude/', str(response.url))
            self.assertNotIn('mental_workload', response.text)
            self.assertIn('<p class="characteristic-help">', response.text)
            self.assertNotIn('Below 100', response.text)
            self.assertIn('No noticeable difference', response.text)
            self.assertNotIn('Apart from', response.text)
            self.assertNotIn('name="unintended_changes"', response.text)
            player = Player.objects_get(session_id=session_id, round_number=round_number)
            trial = trial_for(player)
            if round_number == 1:
                starting = player.started_at
                refreshed = self.client.get(response.url)
                self.assertEqual(refreshed.status_code, 200)
                db.expire_all()
                self.assertEqual(player.started_at, starting)
            values = dict(magnitude_estimate=100, reference_playbacks=2, comparison_playbacks=1,
                          discrimination='3')
            if round_number == 1:
                unheard = self.post(response, **dict(values, reference_playbacks=0))
                self.assertIn('/Magnitude/', str(unheard.url))
                self.assertFalse(player.trial_completed)
                bad_rating = self.post(response, **dict(values, discrimination='6'))
                self.assertIn('/Magnitude/', str(bad_rating.url))
                invalid = self.post(response, **dict(values, magnitude_estimate=-1))
                self.assertIn('/Magnitude/', str(invalid.url))
                values['magnitude_estimate'] = 0
            response = self.post(response, **values)
            if round_number in (11, 22):
                self.assertIn('/BaseEvaluation/', str(response.url))
                self.assertIn('Play Base sound', response.text)
                self.assertIn('e.g. 1 hour or more', response.text)
                self.assertFalse(pp.pretest_completed)
                ratings = dict(pleasantness=4, annoyance=2, comfort=5)
                if round_number == 11:
                    self.assertIn('Play Instruction', response.text)
                    self.assertNotIn('garden', response.text.lower())
                    audio_response = self.client.get('/static/stimuli/spoken-instruction.mp3')
                    self.assertEqual(audio_response.status_code, 200)
                    self.assertGreater(len(audio_response.content), 1000)
                    response = self.post(response, **ratings)
                    self.assertIn('/BaseEvaluation/', str(response.url))
                    ratings['spoken_attention_answer'] = ' Garden '
                else:
                    self.assertNotIn('spoken_attention_answer', response.text)
                response = self.post(response, **ratings)
        self.assertIn('/ThankYou/', str(response.url))
        self.assertIn('Your answers have been recorded.', response.text)
        self.assert_prolific_button(response, 'C1JT8UF6')
        self.assertNotIn('cc=C1DBVBSS', response.text)
        self.assertNotIn('cc=CL286XZV', response.text)
        self.assertEqual(json.dumps(pp.trial_schedule), original)
        self.assertTrue(pp.pretest_completed)
        self.assertEqual(len(pp.catch_results), 2)
        exported = list(custom_export(Player.objects_filter(session_id=session_id).order_by('round_number')))
        first = dict(zip(exported[0], exported[1]))
        self.assertEqual(first['magnitude_estimate'], 0)
        self.assertEqual(first['prolific_id'], 'prolific-test')
        self.assertEqual(first['reference_playbacks'], 2)
        self.assertEqual(first['discrimination'], '3')
        self.assertIsNotNone(first['response_time_s'])
        self.assertEqual(len(exported), 23)
        checks = [dict(zip(exported[0], row)) for row in exported[1:]
                  if dict(zip(exported[0], row))['spoken_attention_pass'] is not None]
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0]['spoken_attention_answer'].strip(), 'Garden')
        self.assertIs(checks[0]['spoken_attention_pass'], True)
        self.assertEqual(sum(dict(zip(exported[0], row))['pleasantness'] is not None for row in exported[1:]), 2)
        self.assertEqual(sum(order['completed'] for order in vars_for_admin_report(player.subsession)['orders']), 1)
        from scripts.analyze import analyze
        stream = StringIO()
        csv.writer(stream).writerows(exported)
        stream.seek(0)
        summary = analyze(list(csv.DictReader(stream)), include_pilot=True)
        self.assertEqual(summary['participants'], 1)
        self.assertEqual(len(summary['catches']), 2)
        self.assertEqual(len(summary['base_evaluations']), 2)
        self.assertEqual(sum(cell[level]['zeros'] for cell in summary['cells'] for level in ('low', 'high')), 1)

        from scripts.manage_allocation import withdraw
        withdraw(pp)
        db.commit()
        db.expire_all()
        self.assertEqual(pp.allocation_disposition, 'withdrawn')
        self.assertIsNone(pp.label)
        self.assertIsNone(pp.vars.get('prolific_id'))
        self.assertIsNone(player.field_maybe_none('comfort'))
        self.assertFalse(player.trial_completed)
        self.assertEqual(len(list(custom_export(Player.objects_filter(session_id=session_id)))), 1)

    def test_declining_consent_skips_the_study(self):
        session = self.create(**dict(COLLECTION_CONFIG, allocation_cohort='test-declined-consent'))
        pp = session.get_participants()[0]
        response = self.client.get(f'/InitializeParticipant/{pp.code}')
        response = self.post(response, consent='no')
        self.assertIn('/ThankYou/', str(response.url))
        self.assert_prolific_button(response, 'CL286XZV')
        self.assertNotIn('cc=C1JT8UF6', response.text)
        self.assertEqual(pp.allocation_disposition, 'declined')
        self.assertFalse(pp.pretest_completed)
        self.assertEqual(len(list(custom_export(Player.objects_filter(session_id=session.id)))), 1)

    def test_collection_cohort_fills_quota_and_replaces_a_released_place(self):
        settings = dict(COLLECTION_CONFIG, allocation_cohort='test-cohort', participants_per_order=1)
        first = create_session('stimulus_pretest', num_participants=6, modified_session_config_fields=settings)
        second = create_session('stimulus_pretest', num_participants=6, modified_session_config_fields=settings)
        participants = first.get_participants() + second.get_participants()
        self.assertEqual(len(Counter(tuple(p.base_order) for p in participants)), 12)
        released = participants[0]
        released.allocation_disposition = 'released'
        db.commit()
        replacement = create_session('stimulus_pretest', num_participants=1,
                                     modified_session_config_fields=settings).get_participants()[0]
        self.assertEqual(replacement.base_order, released.base_order)

    def test_collection_all_pairs_reserves_sixty_places_by_default(self):
        session = create_session('stimulus_pretest', num_participants=60,
                                 modified_session_config_fields={'allocation_cohort': 'test-sixty'})
        counts = Counter(tuple(participant.base_order) for participant in session.get_participants())
        self.assertEqual(dict(counts), {order: 5 for pair in PAIRS for order in (pair, pair[::-1])})

    def test_targeted_top_up_assigns_only_the_missing_orders_after_equipment(self):
        cohort = 'test-targeted-top-up'
        baseline = create_session('stimulus_pretest', num_participants=60,
                                  modified_session_config_fields={'allocation_cohort': cohort})
        included_counts = (
            (3, 0), (3, 1), (1, 3), (2, 1), (1, 1), (2, 3),
        )
        included = Counter({order: count for (first, second), counts in zip(PAIRS, included_counts)
                            for order, count in zip(((first, second), (second, first)), counts)})
        expected = Counter({order: 3 - count for order, count in included.items() if count < 3})
        excluded_order = ('base_03', 'base_02')
        baseline_seen = Counter()
        excluded_code = None
        for pp in baseline.get_participants():
            order = tuple(pp.base_order)
            baseline_seen[order] += 1
            if baseline_seen[order] <= included[order]:
                pp.pretest_completed = True
            elif order == excluded_order and excluded_code is None:
                pp.pretest_completed = True
                excluded_code = pp.code
        db.commit()
        session = create_session('pretest_top_up', num_participants=60, modified_session_config_fields={
            'allocation_cohort': cohort,
            'top_up_exclude_participant_codes': excluded_code,
        })
        participants = session.get_participants()
        self.assertTrue(all(not pp.base_order and not pp.trial_schedule for pp in participants))

        def consent(pp, answer='yes'):
            response = self.client.get(f'/InitializeParticipant/{pp.code}?participant_label=top-up-{pp.code}')
            return self.post(response, consent=answer)

        rejected = self.post(consent(participants[0]), audio_setup='device_speakers')
        self.assertIn('/EquipmentCorrection/', str(rejected.url))
        self.assertFalse(participants[0].base_order)
        rejected = self.post(rejected, equipment_confirmation='unavailable')
        self.assertIn('/EquipmentIneligible/', str(rejected.url))
        self.assertFalse(participants[0].base_order)
        consent(participants[1], 'no')
        self.assertFalse(participants[1].base_order)

        held_participants = participants[2:17]
        for index, pp in enumerate(held_participants):
            response = consent(pp)
            if index == 0:
                response = self.post(response, audio_setup='other')
                self.assertFalse(pp.base_order)
                response = self.post(response, equipment_confirmation='external_speakers')
            else:
                response = self.post(response, audio_setup='headphones')
            self.assertIn('/Instructions/', str(response.url))
            self.assertEqual(len(pp.trial_schedule), 22)
        self.assertEqual(Counter(tuple(pp.base_order) for pp in held_participants), expected)

        newcomer = participants[17]
        held = self.post(consent(newcomer), audio_setup='headphones')
        self.assertIn('/Welcome/', str(held.url))
        self.assertIn('temporarily reserved', held.text)
        self.assertFalse(newcomer.base_order)
        abandoned = held_participants[0]
        abandoned_order = list(abandoned.base_order)
        abandoned._last_request_timestamp = 1
        abandoned._last_page_timestamp = 1
        db.commit()
        replacement = self.post(held, audio_setup='headphones')
        self.assertIn('/Instructions/', str(replacement.url))
        self.assertEqual(newcomer.base_order, abandoned_order)
        self.assertEqual(abandoned.allocation_disposition, 'released')
        old_link = self.client.get(f'/InitializeParticipant/{abandoned.code}')
        self.assertIn('/ThankYou/', str(old_link.url))
        self.assertIn('reservation expired', old_link.text)
        self.assertFalse(abandoned.pretest_completed)
        self.assertNotIn('Return to Prolific', old_link.text)

        for pp in [*held_participants[1:], newcomer]:
            pp.pretest_completed = True
        db.commit()
        finished = self.post(consent(participants[18]), audio_setup='headphones')
        self.assertIn('All study places have now been filled', finished.text)
        self.assertFalse(participants[18].base_order)
        player = Player.objects_filter(session_id=session.id, round_number=1).first()
        report = vars_for_admin_report(player.subsession)
        self.assertTrue(report['top_up'])
        self.assertTrue(all(row['completed'] == 3 and row['needed'] == 0 for row in report['orders']))

    def test_six_pair_configs_counterbalance_both_orders(self):
        for first, second in PAIRS:
            session = create_session(f'pretest_{first[-2:]}_{second[-2:]}', num_participants=2,
                                     modified_session_config_fields={'pilot': True})
            orders = {tuple(p.base_order) for p in session.get_participants()}
            self.assertEqual(orders, {(first, second), (second, first)})

    def test_fixed_top_up_fills_two_places_in_only_the_missing_order(self):
        cohort = 'test-fixed-top-up'
        config = {'allocation_cohort': cohort}
        baseline = create_session('stimulus_pretest', num_participants=36,
                                  modified_session_config_fields=config)
        order = ['base_03', 'base_02']
        included, excluded, _ = [p for p in baseline.get_participants() if p.base_order == order]
        for pp in (included, excluded):
            pp.pretest_completed = True
        db.commit()
        create_session('pretest_top_up', num_participants=2, modified_session_config_fields={
            **config, 'top_up_exclude_participant_codes': excluded.code,
        })
        session = create_session('pretest_amb1_rand10', num_participants=3, modified_session_config_fields=config)
        report_player = Player.objects_filter(session_id=session.id, round_number=1).first()
        report = vars_for_admin_report(report_player.subsession)
        self.assertEqual(report['orders'], [
            dict(order='base_03-base_02', completed=1, held=0, needed=2, available=2),
        ])
        for index, pp in enumerate(session.get_participants()):
            response = self.client.get(f'/InitializeParticipant/{pp.code}?participant_label=fixed-{index}')
            response = self.post(response, consent='yes')
            self.assertFalse(pp.base_order)
            response = self.post(response, audio_setup='headphones')
            if index < 2:
                self.assertIn('/Instructions/', str(response.url))
                self.assertEqual(pp.base_order, order)
                self.assertEqual([pp.trial_schedule[i]['base_id'] for i in (0, 11)], order)
                pp.pretest_completed = True
                db.commit()
            else:
                self.assertIn('All study places have now been filled', response.text)
                self.assertFalse(pp.base_order)
        self.assertEqual(vars_for_admin_report(report_player.subsession)['orders'][0]['needed'], 0)

    def test_equipment_screening_and_required_id(self):
        routes = (
            ('device_speakers', 'unavailable', 'EquipmentIneligible', 'CL286XZV', 'equipment_ineligible'),
            ('device_speakers', 'external_speakers', 'Instructions', None, ''),
            ('other', 'headphones', 'Instructions', None, ''),
        )
        for index, (equipment, correction, page, code, disposition) in enumerate(routes):
            with self.subTest(page=page, equipment=equipment):
                session = self.create(**dict(COLLECTION_CONFIG, **PREVIOUS_WORKSPACE,
                                             allocation_cohort=f'test-screening-{index}'))
                pp = session.get_participants()[0]
                response = self.client.get(f'/InitializeParticipant/{pp.code}')
                response = self.post(response, consent='yes')
                self.assertIn('/Welcome/', str(response.url))
                response = self.post(response, audio_setup=equipment)
                self.assertIn('/Welcome/', str(response.url))
                response = self.post(response, prolific_id='test-screening', audio_setup=equipment)
                self.assertIn('/EquipmentCorrection/', str(response.url))
                response = self.post(response, equipment_confirmation=correction)
                self.assertIn(f'/{page}/', str(response.url))
                self.assertEqual(pp.allocation_disposition, disposition)
                self.assertFalse(pp.pretest_completed)
                if code:
                    self.assert_prolific_button(response, code)
                    self.assertNotIn('cc=C1MP2MZ0', response.text)
                    self.assertNotIn('cc=C1JT8UF6', response.text)
                    trial_players = Player.objects_filter(session_id=session.id)
                    self.assertTrue(all(not player.trial_completed for player in trial_players))
                    self.assertEqual(len(list(custom_export(trial_players))), 1)
                else:
                    self.assertEqual(pp.audio_setup, correction)

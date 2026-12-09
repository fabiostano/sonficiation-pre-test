from otree.api import Bot
from . import BaseEvaluation, Magnitude, trial_for
from .config import TREATMENT_ORDERS


class PlayerBot(Bot):
    def play_round(self):
        participant = self.player.participant
        if participant.vars.get('screening_outcome') == 'equipment_ineligible':
            assert participant.treatment_group == 0 and not participant.trial_schedule
            return
        trial = trial_for(self.player)
        order = TREATMENT_ORDERS[participant.treatment_group]
        assert tuple(participant.base_order) == order
        endpoint = trial['endpoint']
        if self.round_number == 23:
            assert endpoint == 'repeat'
            assert not participant.pretest_completed
            original = participant.trial_schedule[trial['repeat_of_trial_index'] - 1]
            assert original['endpoint'] in ('low', 'high')
            assert trial['main_trial_index'] is None
            for name in ('base_id', 'characteristic', 'baseline_audio', 'manipulated_audio'):
                assert trial[name] == original[name]
        else:
            assert trial['base_id'] == order[(self.round_number - 1) // 11]
        assert trial['baseline_audio'].endswith('-33333.wav')
        assert (trial['manipulated_audio'] == trial['baseline_audio']) == (endpoint == 'catch')
        values = dict(magnitude_estimate={'low': 50, 'high': 200, 'catch': 100, 'repeat': 42}[endpoint],
                      reference_playbacks=1, comparison_playbacks=2,
                      reference_listen_time_s=3.25, comparison_listen_time_s=17.5)
        if self.session.config.get('collect_discrimination', True):
            values['discrimination'] = '1' if trial['endpoint'] == 'catch' else '4'
        yield Magnitude, values
        if self.round_number in (11, 22):
            ratings = dict(pleasantness=4, annoyance=2, comfort=4)
            if self.round_number == 11:
                ratings['spoken_attention_answer'] = 'river'
            yield BaseEvaluation, ratings

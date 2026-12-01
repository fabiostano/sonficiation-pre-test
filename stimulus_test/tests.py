from otree.api import Bot
from . import BaseEvaluation, Magnitude, trial_for


class PlayerBot(Bot):
    def play_round(self):
        trial = trial_for(self.player)
        values = dict(magnitude_estimate={'low': 50, 'high': 200, 'catch': 100}[trial['endpoint']],
                      reference_playbacks=1, comparison_playbacks=1)
        if self.session.config.get('collect_discrimination', True):
            values['discrimination'] = '1' if trial['endpoint'] == 'catch' else '4'
        yield Magnitude, values
        if self.round_number in (11, 22):
            ratings = dict(pleasantness=4, annoyance=2, comfort=4)
            if self.round_number == 11:
                ratings['spoken_attention_answer'] = 'river'
            yield BaseEvaluation, ratings

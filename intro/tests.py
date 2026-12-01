from otree.api import Bot
from . import Consent, Welcome, Instructions, Practice


class PlayerBot(Bot):
    def play_round(self):
        yield Consent, dict(consent='yes')
        yield Welcome, dict(prolific_id='pilot', audio_setup='headphones')
        yield Instructions
        if self.session.config.get('enable_practice', True):
            yield Practice, dict(practice_magnitude=150, reference_playbacks=1, comparison_playbacks=1)

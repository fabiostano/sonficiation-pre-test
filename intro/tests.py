from otree.api import Bot
from . import Consent, EquipmentCorrection, HeadphoneScreen, HeadphoneScreenResult, Instructions, Practice, Welcome
from .headphone_screen import QUIETEST_BY_CLIP, TRIAL_COUNT, trial_order


class PlayerBot(Bot):
    def play_round(self):
        yield Consent, dict(consent='yes')
        pp = self.player.participant
        assert pp.treatment_group == 0
        if pp.id_in_session == 1:
            yield Welcome, dict(prolific_id='pilot', audio_setup='headphones', browser_audio_output='unavailable')
        else:
            yield Welcome, dict(prolific_id='pilot', audio_setup='external_speakers',
                                browser_audio_output='speakers_label')
            assert self.player.participant.treatment_group == 0
            if pp.id_in_session > 2:
                yield EquipmentCorrection, dict(equipment_confirmation='unavailable',
                                                browser_audio_output='speakers_label')
                return
            yield EquipmentCorrection, dict(equipment_confirmation='headphones',
                                            browser_audio_output='headphones_label')
        if self.session.config.get('enable_headphone_screen', True):
            order = trial_order(self.player.participant)
            assert len(set(order)) == TRIAL_COUNT
            right = [QUIETEST_BY_CLIP[index - 1] for index in order]
            answers = right if pp.id_in_session == 1 else [answer % 3 + 1 for answer in right]
            yield HeadphoneScreen, dict(headphone_screen_answers=''.join(map(str, answers)))
            if self.session.pretest['pilot']:
                yield HeadphoneScreenResult
        yield Instructions
        if self.session.config.get('enable_practice', True):
            yield Practice, dict(practice_magnitude=150, reference_playbacks=1, comparison_playbacks=1)

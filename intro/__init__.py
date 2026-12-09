import math

from otree.api import *

from .headphone_screen import TRIAL_COUNT, correct_answers, trial_order

doc = 'Consent, listening setup, and sound-only practice.'
PLAYBACK_FIELDS = ['reference_playbacks', 'comparison_playbacks']
PLAYBACK_INSTRUCTION = 'Play both sounds at least once before entering your estimate.'
BROWSER_AUDIO_OUTPUT_VALUES = (
    'unavailable', 'output_not_exposed', 'default_unknown', 'label_hidden',
    'headphones_label', 'speakers_label', 'other_label',
)


class C(BaseConstants):
    NAME_IN_URL = 'intro'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    consent = models.StringField(choices=[('yes', 'I agree'), ('no', 'I do not agree')],
                                 widget=widgets.RadioSelect, label='Do you consent to take part?')
    # Keep these columns for older databases and verified withdrawal requests.
    hearing_consent = models.BooleanField(blank=True)
    hearing_eligible = models.StringField(blank=True)
    prolific_id = models.StringField(label='Prolific ID')
    audio_setup = models.StringField(
        label='What are you listening with?',
        choices=[('headphones', 'Headphones'), ('external_speakers', 'External high-quality speakers'),
                 ('device_speakers', 'Laptop or smartphone speakers'), ('other', 'Other')],
        widget=widgets.RadioSelect,
    )
    equipment_confirmation = models.StringField(
        label='Which option applies to you?',
        choices=[('headphones', 'I am now using headphones.'),
                 ('unavailable', 'I do not currently have access to headphones.')],
        widget=widgets.RadioSelect,
    )
    browser_audio_output = models.StringField(blank=True, choices=list(BROWSER_AUDIO_OUTPUT_VALUES))
    headphone_screen_answers = models.StringField(max_length=TRIAL_COUNT)
    practice_magnitude = models.FloatField(label='Your estimate for Sound B')
    reference_playbacks = models.IntegerField(blank=True, min=0)
    comparison_playbacks = models.IntegerField(blank=True, min=0)


def practice_magnitude_error_message(player, value):
    return estimate_error(value)


def estimate_error(value):
    if not math.isfinite(value) or value < 0 or value != int(value):
        return 'Enter a whole number of zero or greater.'


def playback_error(values):
    if any((values.get(field) or 0) < 1 for field in PLAYBACK_FIELDS):
        return PLAYBACK_INSTRUCTION


def can_take_part(participant):
    return bool(participant.consented and not participant.vars.get('screening_outcome'))


def volume_audio(session):
    setup = session.pretest
    return setup['aliases'][setup['manifest']['volume_check']['audio']]


class Consent(Page):
    form_model = 'player'
    form_fields = ['consent']

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.participant.consented = player.consent == 'yes'
        if player.participant.consented:
            player.participant.vars['consent_notice_version'] = player.session.config.get('consent_notice_version', '')
        else:
            player.participant.allocation_disposition = 'declined'


class Welcome(Page):
    form_model = 'player'

    @staticmethod
    def is_displayed(player):
        return can_take_part(player.participant)

    @staticmethod
    def get_form_fields(player):
        fields = ['audio_setup', 'browser_audio_output']
        return fields if (player.participant.label or '').strip() else ['prolific_id', *fields]

    @staticmethod
    def error_message(player, values):
        if not (player.participant.label or '').strip() and not (values.get('prolific_id') or '').strip():
            return dict(prolific_id='Enter your Prolific ID.')

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=volume_audio(player.session),
                    show_prolific_id=not (player.participant.label or '').strip())

    @staticmethod
    def before_next_page(player, timeout_happened):
        if player.audio_setup == 'headphones':
            from stimulus_test import assign_treatment_order
            assign_treatment_order(player)
        pp = player.participant
        pp.prolific_id = (pp.label or '').strip() or player.prolific_id.strip()
        pp.audio_setup = player.audio_setup
        pp.browser_audio_output = player.browser_audio_output or 'unavailable'


class EquipmentCorrection(Page):
    form_model = 'player'
    form_fields = ['equipment_confirmation', 'browser_audio_output']

    @staticmethod
    def is_displayed(player):
        pp = player.participant
        return can_take_part(pp) and pp.audio_setup != 'headphones'

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=volume_audio(player.session))

    @staticmethod
    def before_next_page(player, timeout_happened):
        pp = player.participant
        if player.equipment_confirmation == 'headphones':
            from stimulus_test import assign_treatment_order
            assign_treatment_order(player)
            pp.audio_setup = 'headphones'
        else:
            pp.vars['screening_outcome'] = 'equipment_ineligible'
            pp.allocation_disposition = 'equipment_ineligible'
        pp.browser_audio_output = player.browser_audio_output or 'unavailable'


class HeadphoneScreen(Page):
    form_model = 'player'
    form_fields = ['headphone_screen_answers']

    @staticmethod
    def is_displayed(player):
        return can_take_part(player.participant) and player.session.config.get('enable_headphone_screen', True)

    @staticmethod
    def vars_for_template(player):
        clips = trial_order(player.participant)
        trials = [
            dict(number=i, tones=[
                dict(position=position, label=f'Tone {position}',
                     audio=f'stimuli/headphone-screen/{clip}-{position}.wav')
                for position in range(1, 4)
            ])
            for i, clip in enumerate(clips, 1)
        ]
        return dict(trials=trials, trial_count=TRIAL_COUNT)

    @staticmethod
    def error_message(player, values):
        answers = values.get('headphone_screen_answers') or ''
        if len(answers) != TRIAL_COUNT or any(answer not in '123' for answer in answers):
            return f'Choose the quietest tone in all {TRIAL_COUNT} rounds.'

    @staticmethod
    def before_next_page(player, timeout_happened):
        pp = player.participant
        order = trial_order(pp)
        expected = correct_answers(order)
        result = sum(answer == target for answer, target in zip(player.headphone_screen_answers, expected))
        pp.vars['headphone_screen_clip_order'] = order
        pp.vars['headphone_screen_correct_answers'] = expected
        pp.vars['headphone_screen_score'] = result
        pp.vars['headphone_screen_trial_count'] = TRIAL_COUNT


class HeadphoneScreenResult(Page):
    @staticmethod
    def is_displayed(player):
        return (can_take_part(player.participant) and player.session.pretest['pilot']
                and 'headphone_screen_score' in player.participant.vars)

    @staticmethod
    def vars_for_template(player):
        values = player.participant.vars
        return dict(score=values['headphone_screen_score'],
                    trial_count=values.get('headphone_screen_trial_count', 6))


class Instructions(Page):
    @staticmethod
    def is_displayed(player):
        return can_take_part(player.participant)


class Practice(Page):
    form_model = 'player'
    form_fields = ['practice_magnitude', *PLAYBACK_FIELDS]

    @staticmethod
    def error_message(player, values):
        return playback_error(values)

    @staticmethod
    def is_displayed(player):
        return can_take_part(player.participant) and player.session.config.get('enable_practice', True)

    @staticmethod
    def vars_for_template(player):
        setup = player.session.pretest
        practice = setup['manifest']['practice']
        return dict(audio_a=setup['aliases'][practice['reference']], audio_b=setup['aliases'][practice['comparison']],
                    playback_key=f'{player.participant.code}-practice', playback_instruction=PLAYBACK_INSTRUCTION)


page_sequence = [Consent, Welcome, EquipmentCorrection, HeadphoneScreen, HeadphoneScreenResult,
                 Instructions, Practice]

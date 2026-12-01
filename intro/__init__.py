import math

from otree.api import *

doc = 'Consent, listening setup, and sound-only practice.'
PLAYBACK_FIELDS = ['reference_playbacks', 'comparison_playbacks']
PLAYBACK_INSTRUCTION = 'Play both sounds at least once before entering your estimate.'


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
                 ('external_speakers', 'I am now using high-quality external speakers.'),
                 ('unavailable', 'I do not currently have access to either.')],
        widget=widgets.RadioSelect,
    )
    practice_magnitude = models.FloatField(label='Your estimate for Sound B')
    reference_playbacks = models.IntegerField(blank=True, min=0)
    comparison_playbacks = models.IntegerField(blank=True, min=0)


def practice_magnitude_error_message(player, value):
    if not math.isfinite(value) or value < 0:
        return 'Enter a finite number of zero or greater. Decimals are allowed.'


def playback_error(values):
    if any((values.get(field) or 0) < 1 for field in PLAYBACK_FIELDS):
        return PLAYBACK_INSTRUCTION


def can_take_part(participant):
    return bool(participant.consented and not participant.vars.get('screening_outcome')
                and (participant.allocation_disposition != 'released'
                     or not participant.session.pretest.get('top_up_target')))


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
        return ['audio_setup'] if (player.participant.label or '').strip() else ['prolific_id', 'audio_setup']

    @staticmethod
    def error_message(player, values):
        if not (player.participant.label or '').strip() and not (values.get('prolific_id') or '').strip():
            return dict(prolific_id='Enter your Prolific ID.')
        if values['audio_setup'] in ('headphones', 'external_speakers'):
            from stimulus_test import reserve_top_up_order
            return reserve_top_up_order(player)

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=volume_audio(player.session),
                    show_prolific_id=not (player.participant.label or '').strip())

    @staticmethod
    def before_next_page(player, timeout_happened):
        pp = player.participant
        pp.prolific_id = (pp.label or '').strip() or player.prolific_id.strip()
        pp.audio_setup = player.audio_setup


class EquipmentCorrection(Page):
    form_model = 'player'
    form_fields = ['equipment_confirmation']

    @staticmethod
    def is_displayed(player):
        pp = player.participant
        return can_take_part(pp) and pp.audio_setup in ('device_speakers', 'other')

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=volume_audio(player.session))

    @staticmethod
    def error_message(player, values):
        if values['equipment_confirmation'] != 'unavailable':
            from stimulus_test import reserve_top_up_order
            return reserve_top_up_order(player)

    @staticmethod
    def before_next_page(player, timeout_happened):
        pp = player.participant
        if player.equipment_confirmation == 'unavailable':
            pp.vars['screening_outcome'] = 'equipment_ineligible'
            pp.allocation_disposition = 'equipment_ineligible'
        else:
            pp.audio_setup = player.equipment_confirmation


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


page_sequence = [Consent, Welcome, EquipmentCorrection, Instructions, Practice]

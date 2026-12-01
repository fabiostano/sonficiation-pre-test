from urllib.parse import urlencode

from otree.api import *

from settings import PROLIFIC_CODES

doc = 'Study completion and Prolific return.'

# Existing oTree sessions retain the codes saved when they were created.
PREVIOUS_WORKSPACE_CODES = {
    'C1DBVBSS': PROLIFIC_CODES['prolific_completion_code'],
    'C1MP2MZ0': PROLIFIC_CODES['prolific_equipment_completion_code'],
}


class C(BaseConstants):
    NAME_IN_URL = 'outro'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    # Preserve fields for sessions that collected questionnaire responses.
    age = models.IntegerField(label='Age in years (optional)', min=18, blank=True)
    gender = models.StringField(label='Gender (optional)', blank=True)
    music_experience = models.IntegerField(label='Years of musical training or regular musical practice (optional)',
                                          min=0, blank=True)
    listening_device = models.StringField(label='Which device did you use?',
                                          choices=[('computer', 'Computer'), ('tablet', 'Tablet'),
                                                   ('phone', 'Phone'), ('other', 'Other')])
    technical_issues = models.LongStringField(
        label='Did you experience any technical or listening difficulties? (optional)', blank=True)


class Feedback(Page):
    # Keep the page index stable for sessions created before the questionnaire was removed.
    @staticmethod
    def is_displayed(player):
        return False


def prolific_return(player, code_field):
    code = player.session.config.get(code_field, '').strip() if code_field else ''
    code = PREVIOUS_WORKSPACE_CODES.get(code, code)
    if code and not player.session.pretest['pilot']:
        return dict(prolific_url='https://app.prolific.com/submissions/complete?' + urlencode({'cc': code}),
                    prolific_code=code)
    return dict(prolific_url='', prolific_code='')


class EquipmentIneligible(Page):
    @staticmethod
    def is_displayed(player):
        return player.participant.vars.get('screening_outcome') == 'equipment_ineligible'

    @staticmethod
    def vars_for_template(player):
        return prolific_return(player, 'prolific_equipment_completion_code')


class ThankYou(Page):
    @staticmethod
    def is_displayed(player):
        return not player.participant.vars.get('screening_outcome')

    @staticmethod
    def vars_for_template(player):
        pp = player.participant
        code_field = None
        if pp.pretest_completed:
            code_field = 'prolific_completion_code'
        elif pp.allocation_disposition == 'declined':
            code_field = 'prolific_equipment_completion_code'
        expired = pp.allocation_disposition == 'released' and bool(player.session.pretest.get('top_up_target'))
        return dict(completed=pp.pretest_completed, expired=expired, **prolific_return(player, code_field))


page_sequence = [Feedback, ThankYou, EquipmentIneligible]

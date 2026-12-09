import hashlib
import json
import time
from collections import Counter
from os import environ
from pathlib import Path
from random import SystemRandom
from urllib.parse import urlencode

from otree.api import *
from otree.database import db
from sqlalchemy import func

from intro import PLAYBACK_FIELDS, PLAYBACK_INSTRUCTION, can_take_part, estimate_error, playback_error
from intro.privacy import validate_recruitment_config

from .catalog import (MANIFEST_PATH, SPOKEN_ATTENTION_AUDIO, load_manifest, manifest_digest,
                      prepare_audio, validate_distinct_audio)
from .config import CHARACTERISTICS, REFERENCE_MAGNITUDE, TREATMENT_ORDERS
from .schedule import generate_schedule, order_key

doc = 'Acoustic magnitude estimation with two counterbalanced base-stimulus blocks.'


class C(BaseConstants):
    NAME_IN_URL = 'stimulus_test'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 23
    REFERENCE_MAGNITUDE = REFERENCE_MAGNITUDE


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


QUALITY = ['pleasantness', 'annoyance', 'comfort']
LISTEN_TIME_FIELDS = ['reference_listen_time_s', 'comparison_listen_time_s']
SPOKEN_ATTENTION_WORD = 'garden'


class Player(BasePlayer):
    magnitude_estimate = models.FloatField(label='Your estimate for Sound B')
    discrimination = models.StringField(choices=[str(value) for value in range(1, 6)],
                                        widget=widgets.RadioSelectHorizontal)
    unintended_changes = models.LongStringField(blank=True)  # Historical questionnaire responses.
    spoken_attention_answer = models.StringField(label='Type the word requested in the audio', max_length=100)
    started_at = models.FloatField()
    response_time_s = models.FloatField()
    reference_playbacks = models.IntegerField(blank=True, min=0)
    comparison_playbacks = models.IntegerField(blank=True, min=0)
    reference_listen_time_s = models.FloatField(blank=True, min=0)
    comparison_listen_time_s = models.FloatField(blank=True, min=0)
    pleasantness = models.IntegerField(choices=list(range(1, 6)), widget=widgets.RadioSelectHorizontal)
    annoyance = models.IntegerField(choices=list(range(1, 6)), widget=widgets.RadioSelectHorizontal)
    comfort = models.IntegerField(choices=list(range(1, 6)), widget=widgets.RadioSelectHorizontal)
    trial_completed = models.BooleanField(initial=False)


def magnitude_estimate_error_message(player, value):
    return estimate_error(value)


def spoken_attention_is_correct(answer):
    return answer.strip().casefold() == SPOKEN_ATTENTION_WORD if answer is not None else None


def creating_session(subsession):
    if subsession.round_number != 1:
        return
    session = subsession.session
    config = session.config
    pilot = session.is_demo or config.get('pilot', False)
    manifest = load_manifest(Path(config.get('manifest_path') or MANIFEST_PATH))
    aliases = prepare_audio(manifest)
    validate_distinct_audio(manifest, aliases)
    if not pilot:
        validate_recruitment_config(config)
    session.pretest = dict(manifest=manifest, aliases=aliases, manifest_sha256=manifest_digest(manifest),
                           pilot=pilot, cohort=config.get('allocation_cohort', 'acoustic-pretest-v2'),
                           include_repeat=True, reference_magnitude=REFERENCE_MAGNITUDE)
    for player in subsession.get_players():
        pp = player.participant
        pp.treatment_group = 0
        pp.base_order = []
        pp.trial_schedule = []
        pp.allocation_disposition = ''
        pp.catch_results = []
        pp.pretest_completed = False


def assign_treatment_order(player):
    """Balance starts within this session once participants pass equipment screening."""
    session, pp = player.session, player.participant
    if db._db.get_bind().dialect.name == 'postgresql':
        key = int.from_bytes(hashlib.sha256(session.code.encode()).digest()[:8], 'big', signed=True)
        with db._db.no_autoflush:
            db.query(func.pg_advisory_xact_lock(key)).scalar()
        db._db.refresh(pp, ['_vars'])
    if pp.treatment_group:
        return

    counts = Counter(person.treatment_group for person in session.get_participants())
    smallest = min(counts[group] for group in TREATMENT_ORDERS)
    group = SystemRandom().choice([group for group in TREATMENT_ORDERS if counts[group] == smallest])
    order = TREATMENT_ORDERS[group]
    pp.trial_schedule = generate_schedule(session.pretest['manifest'], order,
                                          include_repeat=session.pretest.get('include_repeat', False))
    pp.base_order = list(order)
    pp.treatment_group = group


def vars_for_admin_report(subsession):
    session = subsession.session
    participants = session.get_participants()
    bases = session.pretest['manifest']['bases']
    orders = []
    for group, order in TREATMENT_ORDERS.items():
        assigned = [pp for pp in participants if pp.treatment_group == group]
        orders.append(dict(group=group, order=' → '.join(bases[base]['label'] for base in order),
                           assigned=len(assigned), completed=sum(bool(pp.pretest_completed) for pp in assigned)))
    export_url = ''
    if environ.get('OTREE_PRODUCTION') == '1':
        from admin_export import EXPORT_PATH

        export_url = f'{EXPORT_PATH}?{urlencode(dict(session_code=session.code, format="csv_bom"))}'
    return dict(orders=orders, trial_export_url=export_url)


def trial_for(player):
    return player.participant.trial_schedule[player.round_number - 1]


class Magnitude(Page):
    form_model = 'player'

    @staticmethod
    def is_displayed(player):
        pp = player.participant
        return can_take_part(pp) and player.round_number <= len(pp.trial_schedule)

    @staticmethod
    def get_form_fields(player):
        fields = ['magnitude_estimate', *PLAYBACK_FIELDS, *LISTEN_TIME_FIELDS]
        if player.session.config.get('collect_discrimination', True):
            fields.append('discrimination')
        return fields

    @staticmethod
    def error_message(player, values):
        return playback_error(values)

    @staticmethod
    def vars_for_template(player):
        trial = trial_for(player)
        setup = player.session.pretest
        aliases = setup['aliases']
        if player.field_maybe_none('started_at') is None:
            player.started_at = time.time()
        comparison_total = len(player.participant.trial_schedule)
        return dict(trial=trial, characteristic_info=CHARACTERISTICS[trial['characteristic']],
                    audio_a=aliases[trial['baseline_audio']], audio_b=aliases[trial['manipulated_audio']],
                    progress=(player.round_number - 1) * 100 / comparison_total,
                    comparison_number=player.round_number, comparison_total=comparison_total,
                    playback_key=f'{player.participant.code}-{player.round_number}',
                    playback_instruction=PLAYBACK_INSTRUCTION,
                    show_discrimination=player.session.config.get('collect_discrimination', True))

    @staticmethod
    def before_next_page(player, timeout_happened):
        started = player.field_maybe_none('started_at')
        if started is not None:
            player.response_time_s = round(max(0, time.time() - started), 3)
        player.trial_completed = True
        trial = trial_for(player)
        if trial['endpoint'] == 'repeat':
            player.participant.pretest_completed = True
        if trial['endpoint'] == 'catch':
            pp = player.participant
            pp.catch_results = pp.catch_results + [dict(
                trial_index=trial['trial_index'], estimate=player.magnitude_estimate,
                absolute_error=abs(player.magnitude_estimate - REFERENCE_MAGNITUDE),
                discrimination=player.field_maybe_none('discrimination'))]


class BaseEvaluation(Page):
    form_model = 'player'

    @staticmethod
    def get_form_fields(player):
        return [*QUALITY, 'spoken_attention_answer'] if player.round_number == 11 else QUALITY

    @staticmethod
    def is_displayed(player):
        return can_take_part(player.participant) and player.round_number in (11, 22)

    @staticmethod
    def vars_for_template(player):
        trial = trial_for(player)
        setup = player.session.pretest
        base = setup['manifest']['bases'][trial['base_id']]
        return dict(audio=setup['aliases'][base['audio']], base_number=trial['block_index'],
                    final_page=player.round_number == len(player.participant.trial_schedule),
                    spoken_attention_audio=SPOKEN_ATTENTION_AUDIO if player.round_number == 11 else '')

    @staticmethod
    def before_next_page(player, timeout_happened):
        if player.round_number == 11:
            answer = player.field_maybe_none('spoken_attention_answer')
            player.participant.vars['spoken_attention_pass'] = spoken_attention_is_correct(answer)
        if player.round_number == len(player.participant.trial_schedule):
            player.participant.pretest_completed = True


TRIAL_FIELDS = ['base_id', 'block_index', 'characteristic', 'endpoint', 'reference_id', 'stimulus_id',
                'baseline_audio', 'manipulated_audio', 'reference_parameter_value', 'actual_parameter_value',
                'actual_parameter_unit', 'trial_index', 'main_trial_index', 'mini_block', 'endpoint_position',
                'ask_specificity', 'repeat_of_trial_index']
RESPONSE_FIELDS = ['magnitude_estimate', 'trial_completed', 'reference_playbacks', 'comparison_playbacks',
                   *LISTEN_TIME_FIELDS, 'response_time_s', 'discrimination', 'unintended_changes', *QUALITY,
                   'spoken_attention_answer']
PARTICIPANT_FIELDS = ['prolific_id', 'audio_setup', 'browser_audio_output', 'listening_device', 'age', 'gender',
                      'music_experience', 'technical_issues', 'allocation_disposition',
                      'consent_notice_version', 'headphone_screen_score', 'headphone_screen_trial_count']


def custom_export(players):
    yield ['session_code', 'participant_code', 'allocation_cohort', 'pilot', 'pairing', 'treatment_group', 'base_order',
           'completed', 'catch_results', 'manifest_version', 'manifest_sha256', 'reference_magnitude',
           *PARTICIPANT_FIELDS, *TRIAL_FIELDS, *RESPONSE_FIELDS, 'spoken_attention_pass']
    for player in players:
        pp = player.participant
        if (player.round_number > len(pp.vars.get('trial_schedule') or ()) or pp.vars.get('screening_outcome')
                or pp.allocation_disposition in ('declined', 'withdrawn')):
            continue
        setup = player.session.pretest
        trial = trial_for(player)
        answer = player.field_maybe_none('spoken_attention_answer')
        yield [player.session.code, pp.code, setup['cohort'], setup['pilot'], order_key(sorted(pp.base_order)),
               pp.treatment_group, order_key(pp.base_order), pp.pretest_completed, json.dumps(pp.catch_results),
               setup['manifest']['version'], setup['manifest_sha256'], REFERENCE_MAGNITUDE,
               *(pp.vars.get(name) for name in PARTICIPANT_FIELDS),
               *(trial.get(name) for name in TRIAL_FIELDS),
               *(player.field_maybe_none(name) for name in RESPONSE_FIELDS),
               spoken_attention_is_correct(answer)]


page_sequence = [Magnitude, BaseEvaluation]

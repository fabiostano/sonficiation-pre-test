import hashlib
import json
import math
import time
from collections import Counter
from pathlib import Path
from random import SystemRandom

from otree.api import *
from otree.database import db
from sqlalchemy import func

from intro import PLAYBACK_FIELDS, PLAYBACK_INSTRUCTION, can_take_part, playback_error
from intro.privacy import validate_recruitment_config
from settings import ALL_PAIRS_CONFIG, FIXED_TOP_UP_CONFIG, FIXED_TOP_UP_ORDER, TOP_UP_CONFIG

from .catalog import (MANIFEST_PATH, SPOKEN_ATTENTION_AUDIO, load_manifest, manifest_digest,
                      prepare_audio, validate_distinct_audio)
from .config import CHARACTERISTICS, REFERENCE_MAGNITUDE
from .schedule import ORDERS, PAIRS, allocate, generate_schedule, order_key

doc = 'Acoustic magnitude estimation with two counterbalanced base-stimulus blocks.'


class C(BaseConstants):
    NAME_IN_URL = 'stimulus_test'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 22
    REFERENCE_MAGNITUDE = REFERENCE_MAGNITUDE


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


QUALITY = ['pleasantness', 'annoyance', 'comfort']
SPOKEN_ATTENTION_WORD = 'garden'
COHORT_CONFIGS = (ALL_PAIRS_CONFIG, TOP_UP_CONFIG, FIXED_TOP_UP_CONFIG)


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
    pleasantness = models.IntegerField(choices=list(range(1, 6)), widget=widgets.RadioSelectHorizontal)
    annoyance = models.IntegerField(choices=list(range(1, 6)), widget=widgets.RadioSelectHorizontal)
    comfort = models.IntegerField(choices=list(range(1, 6)), widget=widgets.RadioSelectHorizontal)
    trial_completed = models.BooleanField(initial=False)


def magnitude_estimate_error_message(player, value):
    if not math.isfinite(value) or value < 0:
        return 'Enter a finite number of zero or greater. Decimals are allowed.'


def configure_session(session):
    config = session.config
    quota = config.get('participants_per_order', 5)
    if type(quota) is not int or quota < 1:
        raise ValueError('participants_per_order must be a positive integer.')
    pair = config.get('base_pair')
    if pair is not None and (not isinstance(pair, (list, tuple)) or tuple(pair) not in PAIRS):
        raise ValueError('base_pair must be one of the six configured base pairs.')
    pilot = session.is_demo or config.get('pilot', False)
    path = Path(config.get('manifest_path') or MANIFEST_PATH)
    manifest = load_manifest(path)
    aliases = prepare_audio(manifest)
    if not pilot:
        validate_distinct_audio(manifest, aliases)
        validate_recruitment_config(config)
    stale_minutes = config.get('incomplete_after_minutes', 60)
    if type(stale_minutes) is not int or stale_minutes < 1:
        raise ValueError('incomplete_after_minutes must be a positive integer.')
    fixed_order = FIXED_TOP_UP_ORDER if config['name'] == FIXED_TOP_UP_CONFIG else None
    targeted = config['name'] in (TOP_UP_CONFIG, FIXED_TOP_UP_CONFIG) or config.get('targeted_top_up')
    target = config.get('top_up_target_per_order', 3) if targeted else None
    exclusions = []
    if target is not None:
        if pair or config['name'] not in COHORT_CONFIGS or type(target) is not int or target < 1:
            raise ValueError('Targeted top-up requires a positive top_up_target_per_order.')
        exclusions = config.get('top_up_exclude_participant_codes', '').replace(',', ' ').split()
    session.pretest = dict(manifest=manifest, aliases=aliases, manifest_sha256=manifest_digest(manifest),
                           pilot=pilot, cohort=config.get('allocation_cohort', 'acoustic-pretest'),
                           quota=quota, stale_minutes=stale_minutes,
                           top_up_target=target, top_up_exclusions=exclusions, top_up_order=fixed_order)


def cohort_subsessions(session):
    setup = session.pretest
    for other in Subsession.objects_filter(round_number=1):
        previous = other.session.vars.get('pretest')
        if other.session == session or (not setup['pilot'] and previous and not previous['pilot']
                                       and previous['cohort'] == setup['cohort']):
            yield other


def hold_allocation_lock(cohort):
    # PostgreSQL can create multiple recruitment sessions concurrently.
    # SQLite serializes oTree's session insert transaction itself.
    if db._db.get_bind().dialect.name == 'postgresql':
        key = int.from_bytes(hashlib.sha256(cohort.encode()).digest()[:8], 'big', signed=True)
        with db._db.no_autoflush:
            db.query(func.pg_advisory_xact_lock(key)).scalar()


def creating_session(subsession):
    if subsession.round_number != 1:
        return
    session = subsession.session
    configure_session(session)
    setup = session.pretest
    players = subsession.get_players()
    existing = []
    exclusion_source = None
    if not setup['pilot']:
        hold_allocation_lock(setup['cohort'])
        for other in cohort_subsessions(session):
            if other.session == session:
                continue
            if other.session.pretest['manifest_sha256'] != setup['manifest_sha256']:
                raise ValueError('Use a new allocation_cohort when changing the stimulus manifest.')
            if (setup.get('top_up_order') and not setup['top_up_exclusions']
                    and other.session.pretest.get('top_up_target') and not other.session.pretest.get('top_up_order')
                    and (exclusion_source is None or other.session.id > exclusion_source.id)):
                exclusion_source = other.session
            existing.extend(p.participant.base_order for p in other.get_players()
                            if p.participant.base_order and not p.participant.allocation_disposition)
    if exclusion_source is not None:
        setup = dict(setup, top_up_exclusions=exclusion_source.pretest['top_up_exclusions'])
        session.pretest = setup
    if setup.get('top_up_target'):
        orders = [()] * len(players)
    else:
        pair = session.config.get('base_pair')
        orders = allocate(len(players), existing, setup['quota'], pilot=setup['pilot'],
                          pair=tuple(pair) if pair else None)
    for player, order in zip(players, orders):
        pp = player.participant
        pp.base_order = list(order)
        pp.allocation_disposition = ''
        pp.trial_schedule = generate_schedule(setup['manifest'], order) if order else []
        pp.catch_results = []
        pp.pretest_completed = False


def top_up_orders(setup):
    fixed_order = setup.get('top_up_order')
    return (tuple(fixed_order),) if fixed_order else ORDERS


def top_up_counts(session, release_expired=False):
    """Count eligible completions and live targeted reservations for each order."""
    completed, held = Counter(), Counter()
    exclusions = set(session.pretest['top_up_exclusions'])
    now = time.time()
    unassigned = 0
    for subsession in cohort_subsessions(session):
        other = subsession.session
        if other.config['name'] not in COHORT_CONFIGS:
            continue
        target = other.pretest.get('top_up_target')
        cutoff = now - other.pretest['stale_minutes'] * 60
        for player in subsession.get_players():
            pp = player.participant
            if pp.code in exclusions or pp.vars.get('allocation_disposition'):
                continue
            order = tuple(pp.vars.get('base_order') or ())
            if not order:
                if other == session and not pp.visited:
                    unassigned += 1
                continue
            if pp.pretest_completed:
                completed[order] += 1
            elif target:
                last = pp._last_request_timestamp or pp._last_page_timestamp
                if last and last < cutoff:
                    if release_expired:
                        pp.allocation_disposition = 'released'
                else:
                    held[order] += 1
    return completed, held, unassigned


def reserve_top_up_order(player):
    session = player.session
    setup = session.pretest
    target = setup.get('top_up_target')
    if not target:
        return
    hold_allocation_lock(setup['cohort'])
    pp = player.participant
    db._db.refresh(pp, ['_vars'])
    if pp.base_order:
        return
    completed, held, _ = top_up_counts(session, release_expired=True)
    orders = top_up_orders(setup)
    vacancies = [order for order in orders for _ in range(max(0, target - completed[order] - held[order]))]
    if not vacancies:
        if all(completed[order] >= target for order in orders):
            return 'All study places have now been filled. Please return your submission in Prolific.'
        return 'The remaining study places are temporarily reserved. Please wait a moment and try again.'
    order = SystemRandom().choice(vacancies)
    pp.base_order = list(order)
    pp.trial_schedule = generate_schedule(setup['manifest'], order)


def check_top_up_reservation(player):
    setup = player.session.pretest
    if not setup.get('top_up_target'):
        return
    hold_allocation_lock(setup['cohort'])
    pp = player.participant
    db._db.refresh(pp, ['_vars'])
    if pp.allocation_disposition == 'released':
        return 'Your study reservation expired. Please contact the study team if you have questions.'


def allocation_status(participant, cutoff):
    if participant.allocation_disposition:
        return participant.allocation_disposition
    if participant.pretest_completed:
        return 'completed'
    if not participant.visited:
        return 'reserved'
    last = participant._last_request_timestamp or participant._last_page_timestamp
    return 'inactive' if last and last < cutoff else 'in_progress'


def vars_for_admin_report(subsession):
    setup = subsession.session.vars.get('pretest')
    if not setup:
        return dict(cohort='', pilot=False, quota=0, orders=[], participants=[], top_up=False)
    if target := setup.get('top_up_target'):
        completed, held, unassigned = top_up_counts(subsession.session)
        orders = [dict(order=order_key(order), completed=completed[order], held=held[order],
                       needed=max(0, target - completed[order]),
                       available=max(0, target - completed[order] - held[order]))
                  for order in top_up_orders(setup)]
        return dict(cohort=setup['cohort'], pilot=setup['pilot'], quota=target, top_up=True,
                    orders=orders, unassigned=unassigned)
    statuses = ('reserved', 'in_progress', 'inactive', 'completed', 'declined', 'released', 'excluded',
                'hearing_ineligible', 'equipment_ineligible', 'withdrawn')
    orders = {order: dict(order=order_key(order), **dict.fromkeys(statuses, 0)) for order in ORDERS}
    participants = []
    cutoff = time.time() - setup['stale_minutes'] * 60
    for group in cohort_subsessions(subsession.session):
        for player in group.get_players():
            pp = player.participant
            if not pp.base_order:
                continue
            status = allocation_status(pp, cutoff)
            order = tuple(pp.base_order)
            orders[order][status] += 1
            participants.append(dict(code=pp.code, order=order_key(order), status=status))
    for row in orders.values():
        row['available'] = max(0, setup['quota'] - sum(row[key] for key in statuses[:4]))
    return dict(cohort=setup['cohort'], pilot=setup['pilot'], quota=setup['quota'],
                orders=list(orders.values()), participants=participants, top_up=False)


def trial_for(player):
    return player.participant.trial_schedule[player.round_number - 1]


class Magnitude(Page):
    form_model = 'player'

    @staticmethod
    def is_displayed(player):
        return can_take_part(player.participant)

    @staticmethod
    def get_form_fields(player):
        fields = ['magnitude_estimate', *PLAYBACK_FIELDS]
        if player.session.config.get('collect_discrimination', True):
            fields.append('discrimination')
        return fields

    @staticmethod
    def error_message(player, values):
        return playback_error(values) or check_top_up_reservation(player)

    @staticmethod
    def vars_for_template(player):
        trial = trial_for(player)
        setup = player.session.pretest
        aliases = setup['aliases']
        if player.field_maybe_none('started_at') is None:
            player.started_at = time.time()
        return dict(trial=trial, characteristic_info=CHARACTERISTICS[trial['characteristic']],
                    audio_a=aliases[trial['baseline_audio']], audio_b=aliases[trial['manipulated_audio']],
                    progress=(player.round_number - 1) * 100 / C.NUM_ROUNDS,
                    comparison_number=player.round_number, comparison_total=C.NUM_ROUNDS,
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
        if trial['endpoint'] == 'catch':
            pp = player.participant
            pp.catch_results = pp.catch_results + [dict(
                trial_index=trial['trial_index'], estimate=player.magnitude_estimate,
                absolute_error=abs(player.magnitude_estimate - REFERENCE_MAGNITUDE),
                discrimination=player.field_maybe_none('discrimination'))]


class BaseEvaluation(Page):
    form_model = 'player'

    @staticmethod
    def error_message(player, values):
        return check_top_up_reservation(player)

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
                    spoken_attention_audio=SPOKEN_ATTENTION_AUDIO if player.round_number == 11 else '')

    @staticmethod
    def before_next_page(player, timeout_happened):
        if player.round_number == C.NUM_ROUNDS:
            player.participant.pretest_completed = True


TRIAL_FIELDS = ['base_id', 'block_index', 'characteristic', 'endpoint', 'reference_id', 'stimulus_id',
                'baseline_audio', 'manipulated_audio', 'reference_parameter_value', 'actual_parameter_value',
                'actual_parameter_unit', 'trial_index', 'main_trial_index', 'mini_block', 'endpoint_position',
                'ask_specificity']
RESPONSE_FIELDS = ['magnitude_estimate', 'trial_completed', 'reference_playbacks', 'comparison_playbacks',
                   'response_time_s', 'discrimination', 'unintended_changes', *QUALITY, 'spoken_attention_answer']
PARTICIPANT_FIELDS = ['prolific_id', 'audio_setup', 'listening_device', 'age', 'gender',
                      'music_experience', 'technical_issues', 'allocation_disposition',
                      'consent_notice_version']


def custom_export(players):
    yield ['session_code', 'participant_code', 'allocation_cohort', 'pilot', 'pairing', 'base_order',
           'completed', 'catch_results', 'manifest_version', 'manifest_sha256', 'reference_magnitude',
           *PARTICIPANT_FIELDS, *TRIAL_FIELDS, *RESPONSE_FIELDS, 'spoken_attention_pass']
    for player in players:
        pp = player.participant
        if (not pp.vars.get('trial_schedule') or pp.vars.get('screening_outcome')
                or pp.allocation_disposition in ('declined', 'withdrawn')):
            continue
        setup = player.session.pretest
        trial = trial_for(player)
        answer = player.field_maybe_none('spoken_attention_answer')
        yield [player.session.code, pp.code, setup['cohort'], setup['pilot'], order_key(sorted(pp.base_order)),
               order_key(pp.base_order), pp.pretest_completed, json.dumps(pp.catch_results),
               setup['manifest']['version'], setup['manifest_sha256'], REFERENCE_MAGNITUDE,
               *(pp.vars.get(name) for name in PARTICIPANT_FIELDS),
               *(trial.get(name) for name in TRIAL_FIELDS),
               *(player.field_maybe_none(name) for name in RESPONSE_FIELDS),
               answer.strip().casefold() == SPOKEN_ATTENTION_WORD if answer is not None else None]


page_sequence = [Magnitude, BaseEvaluation]

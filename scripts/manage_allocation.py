"""Manage a pre-test allocation or erase responses after a verified withdrawal."""

import argparse
from pathlib import Path
import sys


def withdraw(participant):
    from intro import PLAYBACK_FIELDS, Player as IntroPlayer
    from outro import Player as OutroPlayer
    from stimulus_test import PARTICIPANT_FIELDS, RESPONSE_FIELDS, Player as TrialPlayer

    fields_by_model = (
        (IntroPlayer, ('consent', 'hearing_consent', 'prolific_id', 'hearing_eligible',
                      'audio_setup', 'equipment_confirmation', 'practice_magnitude', *PLAYBACK_FIELDS)),
        (TrialPlayer, ('started_at', *(field for field in RESPONSE_FIELDS if field != 'trial_completed'))),
        (OutroPlayer, ('age', 'gender', 'music_experience', 'listening_device', 'technical_issues')),
    )
    for model, fields in fields_by_model:
        for player in model.objects_filter(participant_id=participant.id):
            for field in fields:
                setattr(player, field, None)
            if model is TrialPlayer:
                player.trial_completed = False
    for field in (*PARTICIPANT_FIELDS, 'screening_outcome', 'catch_results'):
        participant.vars.pop(field, None)
    participant.label = None
    participant.consented = False
    participant.pretest_completed = False
    participant.allocation_disposition = 'withdrawn'
    participant._index_in_pages = participant._max_page_index + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('participant_code')
    parser.add_argument('disposition', choices=['released', 'excluded', 'restore', 'withdraw'])
    parser.add_argument('--confirm-withdrawal', action='store_true',
                        help='Confirm the participant and their withdrawal request were verified.')
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from otree.main import setup
    setup()
    from otree.database import db
    from otree.models import Participant
    from stimulus_test import cohort_subsessions, hold_allocation_lock
    participant = db.query(Participant).filter_by(code=args.participant_code).one_or_none()
    if participant is None or not participant.vars.get('trial_schedule'):
        parser.error('No acoustic pre-test participant has that code in this database.')
    if args.disposition == 'released' and participant.pretest_completed:
        parser.error('Use excluded for a completed participant.')
    if args.disposition == 'restore' and participant.consented is False:
        parser.error('A declined consent place cannot be restored.')
    config = participant.session.pretest
    if not config['pilot']:
        hold_allocation_lock(config['cohort'])
        if args.disposition == 'restore' and participant.allocation_disposition:
            occupied = sum(p.participant.base_order == participant.base_order and not p.participant.allocation_disposition
                           for group in cohort_subsessions(participant.session) for p in group.get_players())
            if occupied >= config['quota']:
                parser.error('The presentation order is already full.')
    if args.disposition == 'withdraw':
        if not args.confirm_withdrawal:
            parser.error('Verify the request and participant, then pass --confirm-withdrawal to erase responses.')
        withdraw(participant)
    else:
        if participant.allocation_disposition == 'withdrawn':
            parser.error('A withdrawn place cannot be restored or reassigned to the same participant.')
        participant.allocation_disposition = '' if args.disposition == 'restore' else args.disposition
    db.commit()
    print(f'{participant.code}: {args.disposition}')


if __name__ == '__main__':
    main()

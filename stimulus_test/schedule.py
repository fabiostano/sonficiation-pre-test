"""Counterbalanced allocation and persistent trial schedules."""

from random import SystemRandom

from .config import CHARACTERISTICS


def order_key(order):
    return '-'.join(order)


def generate_schedule(manifest, order, rng=None, *, include_repeat=True):
    rng = rng or SystemRandom()
    lookup = {(row['base_id'], row['characteristic'], row['endpoint']): row
              for row in manifest['stimuli']}
    schedule = []
    main_position = 0
    for block, base_id in enumerate(order, 1):
        characteristics = list(CHARACTERISTICS)
        rng.shuffle(characteristics)
        catch_after = rng.randrange(1, 5)
        for mini_block, characteristic in enumerate(characteristics, 1):
            endpoints = ['low', 'high']
            rng.shuffle(endpoints)
            for position, endpoint in enumerate(endpoints, 1):
                row = lookup[base_id, characteristic, endpoint]
                schedule.append(dict(row, trial_index=len(schedule) + 1, block_index=block,
                                     mini_block=mini_block, endpoint_position=position,
                                     main_trial_index=main_position + 1))
                main_position += 1
            if mini_block == catch_after:
                schedule.append(dict(row, trial_index=len(schedule) + 1, block_index=block,
                                     mini_block=mini_block, endpoint_position=3, main_trial_index=None,
                                     endpoint='catch',
                                     manipulated_audio=row['baseline_audio'], stimulus_id=row['reference_id'],
                                     actual_parameter_value=row.get('reference_parameter_value')))
    if include_repeat:
        original = rng.choice([trial for trial in schedule if trial['main_trial_index'] is not None])
        schedule.append(dict(original, trial_index=len(schedule) + 1, endpoint='repeat',
                             main_trial_index=None, mini_block=None, endpoint_position=None,
                             repeat_of_trial_index=original['trial_index']))
    return schedule

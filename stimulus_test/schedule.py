"""Counterbalanced allocation and persistent trial schedules."""

from collections import Counter
from itertools import combinations
from random import SystemRandom

from .config import BASE_IDS, CHARACTERISTICS

PAIRS = tuple(combinations(BASE_IDS, 2))
ORDERS = tuple(order for pair in PAIRS for order in (pair, pair[::-1]))


def order_key(order):
    return '-'.join(order)


def allocate(size, existing, quota, rng=None, pilot=False, pair=None):
    rng = rng or SystemRandom()
    eligible_orders = (pair, pair[::-1]) if pair else ORDERS
    counts = Counter(map(tuple, existing))
    if not pilot:
        remaining = sum(max(0, quota - counts[order]) for order in eligible_orders)
        if size > remaining:
            raise ValueError(f'Allocation is full: requested {size} places, but only {remaining} are available. '
                             'Increase participants_per_order or release unused places.')
    orders = []
    for _ in range(size):
        available = [order for order in eligible_orders if pilot or counts[order] < quota]
        def load(order):
            return counts[order] + counts[order[::-1]], counts[order]
        balance = min(map(load, available))
        order = rng.choice([order for order in available if load(order) == balance])
        orders.append(order)
        counts[order] += 1
    return orders


def generate_schedule(manifest, order, rng=None):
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
    return schedule

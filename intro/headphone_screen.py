from itertools import permutations
from random import Random

QUIETEST_BY_CLIP = tuple(order.index('quiet') + 1
                         for order in permutations(('quiet', 'same', 'opposite')))
TRIAL_COUNT = 4


def trial_order(participant):
    return Random(participant.code).sample(range(1, len(QUIETEST_BY_CLIP) + 1), TRIAL_COUNT)


def score(answers, order):
    return sum(int(answer) == QUIETEST_BY_CLIP[clip - 1] for answer, clip in zip(answers, order))

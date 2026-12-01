"""Summarize the acoustic pre-test custom export. Run with Python 3."""

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
from random import Random
from statistics import median, stdev


def flag(value):
    return str(value).strip().lower() in ('true', '1')


def proportions(outcomes):
    return outcomes.count(True) / len(outcomes) if outcomes else None


def descriptive(values, rng):
    if not values:
        return dict(n=0, median=None)
    ordered = sorted(median(rng.choices(values, k=len(values))) for _ in range(2000))
    return dict(n=len(values), median=median(values), sd=stdev(values) if len(values) > 1 else None,
                median_ci95=[ordered[50], ordered[1949]], values=sorted(values))


def analyze(rows, include_pilot=False):
    included = [row for row in rows if flag(row['completed']) and flag(row['trial_completed'])
                and not row['allocation_disposition'] and (include_pilot or not flag(row['pilot']))]
    rng = Random(407)
    groups, evaluations, catches = defaultdict(list), defaultdict(list), []
    for row in included:
        if row['pleasantness'] != '':
            evaluations[row['base_id']].append(row)
        if row['endpoint'] == 'catch':
            catches.append(dict(participant_code=row['participant_code'], base_id=row['base_id'],
                                estimate=float(row['magnitude_estimate'])))
        else:
            groups[row['base_id'], row['characteristic']].append(row)

    cells = []
    for (base, characteristic), group in sorted(groups.items()):
        by_person = defaultdict(dict)
        cell = dict(base_id=base, characteristic=characteristic)
        for endpoint in ('low', 'high'):
            trials = [row for row in group if row['endpoint'] == endpoint]
            values = [float(row['magnitude_estimate']) for row in trials]
            for row, value in zip(trials, values):
                by_person[row['participant_code']][endpoint] = value
            correct = proportions([value < 100 if endpoint == 'low' else value > 100 for value in values])
            equal = proportions([value == 100 for value in values])
            positive = [value for value in values if value > 0]
            choices = [row['discrimination'] for row in trials if row['discrimination']]
            specificity = [row['unintended_changes'].split(',') for row in trials if row['unintended_changes']]
            cell[endpoint] = dict(descriptive(values, rng), correct=correct, no_change=equal,
                                  reversed=proportions([value > 100 if endpoint == 'low' else value < 100
                                                        for value in values]),
                                  screening_80_percent=correct >= .8 if correct is not None else None,
                                  geometric_mean_positive=math.exp(sum(map(math.log, positive))/len(positive)) if positive else None,
                                  zeros=values.count(0), zero_fraction=proportions([value == 0 for value in values]),
                                  discriminability=dict(n=len(choices), outcomes=dict(Counter(choices))),
                                  unintended_changes=dict(n=len(specificity),
                                      counts=dict(Counter(change for selection in specificity for change in selection))))
        pairs = [(row['low'], row['high']) for row in by_person.values() if {'low', 'high'} <= row.keys()]
        logs = [(math.log(low)-math.log(100), math.log(high)-math.log(100))
                for low, high in pairs if low > 0 and high > 0]
        cell['paired'] = dict(n=len(pairs), both_correct=proportions([low < 100 < high for low, high in pairs]),
                              pairs_with_zero=len(pairs)-len(logs), positive_log_ratios=logs,
                              symmetry_gap=descriptive([abs(abs(low)-abs(high)) for low, high in logs], rng))
        cells.append(cell)

    return dict(participants=len({row['participant_code'] for row in included}), cells=cells,
                catches=catches, base_evaluations={base: {
                    field: descriptive([int(row[field]) for row in group], rng)
                    for field in ('pleasantness', 'annoyance', 'comfort')
                } for base, group in sorted(evaluations.items())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--include-pilot', action='store_true')
    options = parser.parse_args()
    with options.csv.open(encoding='utf-8-sig', newline='') as handle:
        result = analyze(list(csv.DictReader(handle)), options.include_pilot)
    payload = json.dumps(result, indent=2, allow_nan=False) + '\n'
    if options.output:
        options.output.write_text(payload, encoding='utf-8')
    else:
        print(payload, end='')


if __name__ == '__main__':
    main()

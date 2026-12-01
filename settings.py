import json
from itertools import combinations
from os import environ
from pathlib import Path

BASE_NAMES = {
    'base_01': 'Resonant body drone',
    'base_02': 'rand_10',
    'base_03': 'amb_1',
    'base_04': 'Harmonic drone',
}
PROLIFIC_CODES = dict(
    prolific_completion_code='C1JT8UF6',
    prolific_equipment_completion_code='CL286XZV',
)
ALL_PAIRS_CONFIG = 'stimulus_pretest'
TOP_UP_CONFIG = 'pretest_top_up'
FIXED_TOP_UP_CONFIG = 'pretest_amb1_rand10'
FIXED_TOP_UP_ORDER = ('base_03', 'base_02')
COLLECTION_SETTINGS = dict(
    app_sequence=['intro', 'stimulus_test', 'outro'],
    enable_practice=True,
    participants_per_order=5,
    incomplete_after_minutes=60,
    collect_discrimination=True,
    allocation_cohort='acoustic-pretest-v3',
    pilot=False,
    manifest_path='',
    consent_notice_version='participant-information-v1',
    **PROLIFIC_CODES,
)
if path := environ.get('PRETEST_RECRUITMENT_CONFIG'):
    COLLECTION_SETTINGS.update(json.loads(Path(path).read_text(encoding='utf-8-sig')))
if config_json := environ.get('PRETEST_RECRUITMENT_CONFIG_JSON'):
    COLLECTION_SETTINGS.update(json.loads(config_json))

SESSION_CONFIGS = [
    dict(COLLECTION_SETTINGS, name=ALL_PAIRS_CONFIG, num_demo_participants=1,
         display_name='Acoustic magnitude estimation pre-test (all pairs)'),
    dict(COLLECTION_SETTINGS, name=TOP_UP_CONFIG, num_demo_participants=2,
         top_up_target_per_order=3, top_up_exclude_participant_codes='',
         display_name='Acoustic magnitude estimation pre-test (targeted top-up)'),
    dict(COLLECTION_SETTINGS, name=FIXED_TOP_UP_CONFIG, num_demo_participants=2,
         top_up_target_per_order=3, top_up_exclude_participant_codes='',
         display_name='Acoustic magnitude estimation pre-test (amb_1 → rand_10)'),
    *[
        dict(COLLECTION_SETTINGS, name=f'pretest_{first[-2:]}_{second[-2:]}',
             num_demo_participants=2, base_pair=[first, second],
             display_name=f'Pre-test · {BASE_NAMES[first]} + {BASE_NAMES[second]}')
        for first, second in combinations(BASE_NAMES, 2)
    ],
]

SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=0.00,
    participation_fee=0.00,
    doc='Four-base incomplete-block acoustic magnitude estimation.',
)

PARTICIPANT_FIELDS = ['trial_schedule', 'base_order', 'allocation_disposition', 'pretest_completed',
                      'catch_results', 'consented', 'prolific_id', 'audio_setup', 'listening_device',
                      'age', 'gender', 'music_experience', 'technical_issues']
SESSION_FIELDS = ['pretest']

LANGUAGE_CODE = 'en'
REAL_WORLD_CURRENCY_CODE = 'EUR'
USE_POINTS = False
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')
SECRET_KEY = environ.get('OTREE_SECRET_KEY', 'stimulus-pretest-local-development-only')
DEMO_PAGE_INTRO_HTML = 'Acoustic magnitude estimation: two bases, 20 comparisons plus listening checks.'
INSTALLED_APPS = ['otree']

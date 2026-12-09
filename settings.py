import json
from os import environ
from pathlib import Path

COLLECTION_SETTINGS = dict(
    app_sequence=['intro', 'stimulus_test', 'outro'],
    enable_practice=True,
    enable_headphone_screen=True,
    collect_discrimination=True,
    allocation_cohort='acoustic-pretest-v2',
    pilot=False,
    manifest_path='',
    consent_notice_version='participant-information-v2-headphones',
    prolific_completion_code='CEW0WOGZ',
    prolific_equipment_completion_code='C8BHT4WS',
)
if path := environ.get('PRETEST_V2_RECRUITMENT_CONFIG'):
    COLLECTION_SETTINGS.update(json.loads(Path(path).read_text(encoding='utf-8-sig')))
if config_json := environ.get('PRETEST_V2_RECRUITMENT_CONFIG_JSON'):
    COLLECTION_SETTINGS.update(json.loads(config_json))

SESSION_CONFIGS = [
    dict(COLLECTION_SETTINGS, name='stimulus_pretest_v2', num_demo_participants=2,
         display_name='Acoustic magnitude estimation pre-test V2'),
]
SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=0.00,
    participation_fee=0.00,
    doc='Two bases, counterbalanced across two presentation orders.',
)
PARTICIPANT_FIELDS = [
    'trial_schedule', 'base_order', 'treatment_group', 'allocation_disposition', 'pretest_completed',
    'catch_results', 'consented', 'prolific_id', 'audio_setup', 'browser_audio_output', 'listening_device',
    'age', 'gender', 'music_experience', 'technical_issues',
    'consent_notice_version', 'screening_outcome', 'spoken_attention_pass',
    'headphone_screen_score', 'headphone_screen_trial_count', 'headphone_screen_clip_order',
    'headphone_screen_correct_answers',
]
SESSION_FIELDS = ['pretest']

LANGUAGE_CODE = 'en'
REAL_WORLD_CURRENCY_CODE = 'EUR'
USE_POINTS = False
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')
SECRET_KEY = environ.get('OTREE_SECRET_KEY', 'stimulus-pretest-v2-local-development-only')
DEMO_PAGE_INTRO_HTML = 'Pre-test V2: amb_1 and Resonant Body Drone, 20 comparisons plus listening checks.'
INSTALLED_APPS = ['otree']

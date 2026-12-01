NOTICE_SECTIONS = {
    'controller': 'Data controller',
    'data_protection_officer': 'Data protection officer',
    'scope': 'Data collected and purposes',
    'legal_basis': 'Legal basis',
    'recipients': 'Who receives the data',
    'transfers': 'International transfers and safeguards',
    'retention': 'How long we keep your data',
    'withdrawal': 'How to withdraw your consent or exercise your rights',
    'supervisory_authority': 'Data protection supervisory authority',
}

COMPLETION_FIELDS = (
    'prolific_completion_code',
    'prolific_equipment_completion_code',
)


def validate_recruitment_config(config):
    if not config.get('consent_text', '').strip():
        raise ValueError('Set consent_text to the approved study information before recruitment.')
    notice = config.get('privacy_notice') or {}
    required = ('version', *NOTICE_SECTIONS)
    if not isinstance(notice, dict):
        raise ValueError('privacy_notice must be an object with the approved notice sections.')
    missing = [key for key in required if not isinstance(notice.get(key), str) or not notice[key].strip()]
    if missing:
        raise ValueError('Complete the approved privacy_notice before recruitment: ' + ', '.join(missing))
    codes = [config.get(field, '').strip() for field in COMPLETION_FIELDS]
    if not all(codes) or len(set(codes)) != len(codes):
        raise ValueError('Set distinct Prolific codes for study completion and screen-out.')

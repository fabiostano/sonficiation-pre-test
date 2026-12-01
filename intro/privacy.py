COMPLETION_FIELDS = (
    'prolific_completion_code',
    'prolific_equipment_completion_code',
)


def validate_recruitment_config(config):
    codes = [config.get(field, '').strip() for field in COMPLETION_FIELDS]
    if not all(codes) or len(set(codes)) != len(codes):
        raise ValueError('Set distinct Prolific codes for study completion and screen-out.')

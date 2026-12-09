"""Start the Heroku dyno with production settings and check each release."""

import argparse
import os


def configure_environment():
    env = os.environ
    missing = [key for key in ('OTREE_ADMIN_PASSWORD', 'OTREE_SECRET_KEY', 'DATABASE_URL')
               if not env.get(key, '').strip()]
    if missing:
        raise SystemExit('Missing production config vars: ' + ', '.join(missing))
    database_url = env['DATABASE_URL']
    if database_url.startswith('postgres://'):
        env['DATABASE_URL'] = 'postgresql://' + database_url.removeprefix('postgres://')
    elif not database_url.startswith('postgresql://'):
        raise SystemExit('DATABASE_URL must point to a PostgreSQL database.')

    env['OTREE_PRODUCTION'] = '1'
    env['OTREE_AUTH_LEVEL'] = 'STUDY'
    env.setdefault('PGSSLMODE', 'require')
    for key in ('USE_TEMPLATE_RELOADER', 'OTREE_IN_MEMORY', 'OTREE_EPHEMERAL'):
        env.pop(key, None)


def check_release():
    from pathlib import Path

    import psycopg2

    from intro.privacy import validate_recruitment_config
    from settings import COLLECTION_SETTINGS
    from stimulus_test.catalog import (MANIFEST_PATH, SPOKEN_ATTENTION_AUDIO, load_manifest, prepare_audio,
                                       static_path, validate_distinct_audio)

    validate_recruitment_config(COLLECTION_SETTINGS)
    if COLLECTION_SETTINGS.get('pilot'):
        raise SystemExit('The Heroku recruitment configuration must have pilot disabled.')
    manifest = load_manifest(Path(COLLECTION_SETTINGS.get('manifest_path') or MANIFEST_PATH))
    validate_distinct_audio(manifest, prepare_audio(manifest))
    instruction = static_path(SPOKEN_ATTENTION_AUDIO)
    if not instruction.is_file() or not instruction.stat().st_size:
        raise SystemExit('Missing spoken listening check audio.')

    try:
        connection = psycopg2.connect(os.environ['DATABASE_URL'], connect_timeout=10)
    except psycopg2.OperationalError:
        raise SystemExit('Could not connect to Heroku PostgreSQL. Check the database attachment and config.') from None
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute('ALTER TABLE IF EXISTS intro_player '
                           'ADD COLUMN IF NOT EXISTS browser_audio_output VARCHAR(255)')
            cursor.execute('ALTER TABLE IF EXISTS intro_player '
                           'ADD COLUMN IF NOT EXISTS headphone_screen_answers VARCHAR(6)')
            cursor.execute('ALTER TABLE IF EXISTS stimulus_test_player '
                           'ADD COLUMN IF NOT EXISTS reference_listen_time_s DOUBLE PRECISION, '
                           'ADD COLUMN IF NOT EXISTS comparison_listen_time_s DOUBLE PRECISION')
    finally:
        connection.close()
    print('Production configuration, stimuli and PostgreSQL connection verified.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Validate a release before starting web dynos.')
    args = parser.parse_args()
    configure_environment()
    if args.check:
        check_release()
    else:
        os.environ['USE_TIMEOUT_WORKER'] = '1'
        from otree.main import setup

        setup()
        from otree.cli.prodserver import Command
        from admin_export import register_admin_export

        register_admin_export()
        Command().handle()


if __name__ == '__main__':
    main()

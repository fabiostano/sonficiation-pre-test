"""Manifest validation and byte-for-byte, condition-neutral playback copies."""

import hashlib
import json
import math
import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath

from .config import BASE_IDS, CHARACTERISTICS, ENDPOINTS

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = Path(__file__).with_name('manifest.json')
STATIC_ROOT = PROJECT_ROOT / '_static'
SPOKEN_ATTENTION_AUDIO = 'stimuli/spoken-instruction.mp3'


class ManifestError(ValueError):
    pass


def static_path(relative, static_root=STATIC_ROOT):
    if not isinstance(relative, str) or not relative or '\\' in relative:
        raise ManifestError('Audio paths must be nonempty POSIX paths relative to _static/.')
    path = PurePosixPath(relative)
    if path.is_absolute() or '..' in path.parts or path.suffix.lower() not in {'.mp3', '.wav'}:
        raise ManifestError(f'Invalid audio path relative to _static/: {relative!r}')
    root = Path(static_root).resolve()
    resolved = (root / relative).resolve()
    if not resolved.is_relative_to(root):
        raise ManifestError(f'Audio path escapes _static/: {relative!r}')
    return resolved


def load_manifest(path=MANIFEST_PATH):
    """Validate both bases and their complete Low/High sets."""
    try:
        manifest = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as exc:
        raise ManifestError(f'Cannot read stimulus manifest {path}: {exc}') from exc
    if not isinstance(manifest, dict) or not isinstance(manifest.get('stimuli'), list):
        raise ManifestError('Manifest must contain a stimuli list.')
    if not isinstance(manifest.get('version'), str) or not manifest['version'].strip():
        raise ManifestError('Manifest requires a nonempty version string.')
    expected = {(base, char, endpoint) for base in BASE_IDS
                for char in CHARACTERISTICS for endpoint in ENDPOINTS}
    if not isinstance(manifest.get('bases'), dict) or set(manifest['bases']) != set(BASE_IDS):
        raise ManifestError('Manifest requires one evaluation entry for each base.')
    for base in manifest['bases'].values():
        if not isinstance(base, dict):
            raise ManifestError('Each original base entry must be an object.')
        static_path(base.get('audio'))
        evaluation_levels = dict.fromkeys(CHARACTERISTICS, 1)
        evaluation_levels.update(pitch=3, brightness=3)
        if base.get('levels') != evaluation_levels:
            raise ManifestError('Base evaluations require pitch and brightness at 3 and all other levels at 1.')
    practice = manifest.get('practice')
    if not isinstance(practice, dict) or not {'reference', 'comparison'} <= practice.keys():
        raise ManifestError('Manifest requires separate practice reference and comparison audio.')
    for key in ('reference', 'comparison'):
        static_path(practice[key])
    volume = manifest.get('volume_check')
    if not isinstance(volume, dict) or volume.get('base_id') != 'base_03' or volume.get('levels') != dict.fromkeys(CHARACTERISTICS, 3):
        raise ManifestError('The volume check must use the amb_1 base with all levels set to 3.')
    static_path(volume.get('audio'))
    seen, baselines, manipulated_paths, stimulus_ids, refs = set(), {}, set(), set(), {}
    for index, row in enumerate(manifest['stimuli'], 1):
        if not isinstance(row, dict):
            raise ManifestError(f'Stimulus {index} must be an object.')
        required = ('base_id', 'characteristic', 'endpoint', 'baseline_audio', 'manipulated_audio',
                    'reference_id', 'stimulus_id')
        if any(not isinstance(row.get(key), str) or not row[key] for key in required):
            raise ManifestError(f'Stimulus {index} requires {", ".join(required)}.')
        combination = (row['base_id'], row['characteristic'], row['endpoint'])
        if combination not in expected or combination in seen:
            raise ManifestError(f'Unexpected or duplicate combination: {combination}')
        seen.add(combination)
        for key in ('baseline_audio', 'manipulated_audio'):
            static_path(row[key])
        ref = (row['reference_id'], row['baseline_audio'], row.get('reference_parameter_value'))
        if baselines.setdefault(combination[:2], ref) != ref:
            raise ManifestError(f'Low and high must share a reference for {combination[:2]}.')
        if refs.setdefault(row['reference_id'], row['baseline_audio']) != row['baseline_audio']:
            raise ManifestError('Each reference ID must identify a single audio file.')
        if row['manipulated_audio'] in manipulated_paths:
            raise ManifestError(f'Manipulated audio paths must be unique: {row["manipulated_audio"]}')
        manipulated_paths.add(row['manipulated_audio'])
        stimulus_id = row.get('stimulus_id')
        if stimulus_id is not None:
            if not isinstance(stimulus_id, str) or not stimulus_id or stimulus_id in stimulus_ids:
                raise ManifestError('Optional stimulus_id values must be nonempty, unique strings.')
            stimulus_ids.add(stimulus_id)
        for key in ('reference_parameter_value', 'actual_parameter_value', 'actual_parameter_unit'):
            value = row.get(key)
            if value is not None and (isinstance(value, (list, dict, bool)) or
                                      (isinstance(value, float) and not math.isfinite(value))):
                raise ManifestError(f'{key} must be a scalar value or null.')
    if seen != expected:
        raise ManifestError(f'Expected exactly {len(expected)} comparisons. Missing combinations: {sorted(expected - seen)}')
    if set(refs.values()) & manipulated_paths or set(refs) & stimulus_ids:
        raise ManifestError('Reference and endpoint paths and IDs must be distinct.')
    study_audio = set(refs.values()) | manipulated_paths | {base['audio'] for base in manifest['bases'].values()}
    if {practice['reference'], practice['comparison']} & study_audio:
        raise ManifestError('Practice audio must be separate from study audio.')
    return manifest


def audio_paths(manifest):
    return sorted({row[key] for row in manifest['stimuli'] for key in ('baseline_audio', 'manipulated_audio')}
                  | {row['audio'] for row in manifest['bases'].values()}
                  | {manifest['practice'][key] for key in ('reference', 'comparison')}
                  | {manifest['volume_check']['audio']})


def validate_distinct_audio(manifest, aliases):
    if manifest.get('pilot_only'):
        raise ManifestError('This manifest is configured for the pilot. Supply the approved collection manifest.')
    originals = [aliases[row['audio']] for row in manifest['bases'].values()]
    if len(set(originals)) != len(originals):
        raise ManifestError('The two base stimuli must have distinct audio.')
    for row in manifest['stimuli']:
        if aliases[row['baseline_audio']] == aliases[row['manipulated_audio']]:
            raise ManifestError(f'{row["stimulus_id"]} duplicates its reference.')


def validate_audio_files(manifest, static_root=STATIC_ROOT):
    missing = [path for path in audio_paths(manifest) if not static_path(path, static_root).is_file()]
    empty = [path for path in audio_paths(manifest)
             if static_path(path, static_root).is_file() and static_path(path, static_root).stat().st_size == 0]
    errors = []
    if missing:
        errors.append(f'Missing {len(missing)} of {len(audio_paths(manifest))} required audio files:\n' +
                      '\n'.join(f'  _static/{path}' for path in missing))
    if empty:
        errors.append('Empty audio files:\n' + '\n'.join(f'  _static/{path}' for path in empty))
    if errors:
        raise ManifestError('\n'.join(errors) + '\nSupply the pre-rendered audio files.')


def manifest_digest(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def prepare_audio(manifest, static_root=STATIC_ROOT):
    """Hash and copy existing audio bytes.

    Opaque content-addressed URLs prevent condition labels in the player and
    preserve earlier session audio when a source file is later replaced.
    """
    validate_audio_files(manifest, static_root)
    directory = Path(static_root) / 'stimuli' / 'prepared'
    directory.mkdir(parents=True, exist_ok=True)
    aliases = {}
    for relative in audio_paths(manifest):
        source = static_path(relative, static_root)
        with source.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        expected = manifest.get('sha256_by_audio', {}).get(relative)
        if expected is not None and digest != expected:
            raise ManifestError(f'Audio checksum does not match the V2 manifest: {relative}')
        target = directory / f'{digest}{source.suffix.lower()}'
        if not target.exists():
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as temporary:
                temporary_name = temporary.name
                with source.open('rb') as stream:
                    shutil.copyfileobj(stream, temporary)
            os.replace(temporary_name, target)
        aliases[relative] = f'stimuli/prepared/{target.name}'
    return aliases

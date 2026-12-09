"""Run with: python -m stimulus_test.validate [--prepare]"""

import argparse

from .catalog import MANIFEST_PATH, ManifestError, audio_paths, load_manifest, prepare_audio, validate_audio_files


def main():
    parser = argparse.ArgumentParser(description='Validate the manifest and all required pre-rendered audio files.')
    parser.add_argument('--manifest', default=MANIFEST_PATH)
    parser.add_argument('--prepare', action='store_true', help='Also create condition-neutral playback copies.')
    options = parser.parse_args()
    try:
        manifest = load_manifest(options.manifest)
        validate_audio_files(manifest)
        if options.prepare:
            prepare_audio(manifest)
    except ManifestError as exc:
        parser.exit(1, f'Stimulus validation failed:\n{exc}\n')
    print(f'Validated {len(manifest["stimuli"])} comparisons and {len(audio_paths(manifest))} nonempty audio files.'
          + (' Playback copies prepared.' if options.prepare else ''))


if __name__ == '__main__':
    main()

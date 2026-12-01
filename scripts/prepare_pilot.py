"""Render the four pre-test bases using the Explorer's shared effects."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
EXPLORER = ROOT.parent / 'sonification-stimuli'
sys.path.insert(0, str(EXPLORER / 'src'))

from sonification_stimuli.endpoints import decode_source, encode_mp3


def main():
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        sources = [
            dict(id='base_01', label='Resonant body drone', algorithm='resonant'),
            dict(id='base_02', label='rand_10', recording='stim_rand_10.mp3'),
            dict(id='base_03', label='amb_1', recording='stim_amb_1.mp3'),
            dict(id='base_04', label='Harmonic drone', algorithm='classic'),
        ]
        for entry in sources:
            if 'recording' not in entry:
                continue
            path = next((EXPLORER / 'stimuli').rglob(entry['recording']))
            samples, metadata, _ = decode_source(path, 0, 4)
            decoded = work / (entry['id'] + '.f64')
            samples.tofile(decoded)
            entry.update(samplesPath=str(decoded), metadata=metadata)
        request = work / 'request.json'
        request.write_text(json.dumps(dict(work=str(work), sources=sources,
            dist=str(EXPLORER / 'sites/stimulus-explorer/dist'))), encoding='utf-8')
        node_options = [EXPLORER / '.tools/node-win/node.exe', EXPLORER / '.tools/node/bin/node']
        node = next((str(path) for path in node_options if path.is_file()), 'node')
        subprocess.run([node, str(ROOT / 'scripts/render_pilot.mjs'), str(request)], check=True)
        output = ROOT / '_static/stimuli/pilot'
        output.mkdir(parents=True, exist_ok=True)
        for wav in work.glob('*.wav'):
            encode_mp3(wav, output / (wav.stem + '.mp3'))
        (ROOT / 'stimulus_test/manifest.json').write_bytes((work / 'manifest.json').read_bytes())
        print(f'Prepared {len(list(work.glob("*.wav")))} pre-test MP3s.')


if __name__ == '__main__':
    main()

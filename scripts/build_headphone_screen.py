"""Generate stereo trials using the timing and level contrast in Woods et al. (2017)."""

from array import array
from itertools import permutations
from math import cos, pi, sin
from pathlib import Path
import sys
import wave

RATE = 48000
ROOT = Path(__file__).resolve().parents[1]
PACKED_SILENCE = bytes(RATE // 2 * 4)


def tone(mode):
    channels = array('h')
    amplitude = .10 * (10 ** (-6 / 20) if mode == 'quiet' else 1)
    ramp = round(.1 * RATE)
    for i in range(RATE):
        against_edge = min(i, RATE - 1 - i, ramp)
        envelope = (1 - cos(pi * against_edge / ramp)) / 2
        left = round(32767 * amplitude * envelope * sin(2 * pi * 200 * i / RATE))
        channels.extend((left, -left if mode == 'opposite' else left))
    if sys.byteorder != 'little':
        channels.byteswap()
    return channels.tobytes()


def main():
    dest = ROOT / '_static' / 'stimuli' / 'headphone-screen'
    dest.mkdir(parents=True, exist_ok=True)
    clips = {mode: tone(mode) for mode in ('quiet', 'same', 'opposite')}
    for index, order in enumerate(permutations(clips), 1):
        with wave.open(str(dest / f'{index}.wav'), 'wb') as output:
            output.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
            output.writeframes(PACKED_SILENCE.join(clips[mode] for mode in order))
        for position, mode in enumerate(order, 1):
            with wave.open(str(dest / f'{index}-{position}.wav'), 'wb') as output:
                output.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
                output.writeframes(clips[mode])


if __name__ == '__main__':
    main()

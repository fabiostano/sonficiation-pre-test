"""Populate the pre-test with the Stimulus Explorer's harmonic-drone endpoints.

The Explorer already contains the canonical PCM WAV renders. This script encodes
the reference and levels 1/5 as MP3 and mirrors that 11-file set into every base
directory expected by the pre-test manifest.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import wave

import lameenc


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = PROJECT_ROOT.parent / "sonification-stimuli" / "outputs" / "exploratory_v1"
DEFAULT_DESTINATION = PROJECT_ROOT / "_static" / "stimuli"

SOURCE_FILES = {
    "baseline.mp3": "reference.wav",
    "pitch_low.mp3": "pitch_very_low.wav",
    "pitch_high.mp3": "pitch_very_high.wav",
    "roughness_low.mp3": "roughness_very_low.wav",
    "roughness_high.mp3": "roughness_very_high.wav",
    "brightness_low.mp3": "brightness_very_low.wav",
    "brightness_high.mp3": "brightness_very_high.wav",
    "noisiness_low.mp3": "noisiness_very_low.wav",
    "noisiness_high.mp3": "noisiness_very_high.wav",
    "pulse_frequency_low.mp3": "pulsation_very_low.wav",
    "pulse_frequency_high.mp3": "pulsation_very_high.wav",
}


def pcm_to_16_bit(pcm: bytes, sample_width: int) -> bytes:
    """Convert little-endian PCM to the signed 16-bit input expected by LAME."""
    if sample_width == 2:
        return pcm
    converted = bytearray()
    if sample_width == 1:  # WAV PCM-8 is unsigned.
        for value in pcm:
            converted.extend(((value - 128) << 8).to_bytes(2, "little", signed=True))
        return bytes(converted)
    if sample_width not in (3, 4):
        raise ValueError(f"unsupported PCM sample width: {sample_width} bytes")
    shift = 8 * (sample_width - 2)
    for offset in range(0, len(pcm), sample_width):
        value = int.from_bytes(pcm[offset : offset + sample_width], "little", signed=True)
        converted.extend((value >> shift).to_bytes(2, "little", signed=True))
    return bytes(converted)


def encode_mp3(source: Path, bit_rate: int) -> bytes:
    with wave.open(str(source), "rb") as wav:
        channels = wav.getnchannels()
        sample_rate = wav.getframerate()
        sample_width = wav.getsampwidth()
        if wav.getcomptype() != "NONE" or channels not in (1, 2):
            raise ValueError(f"{source}: require uncompressed mono/stereo PCM WAV")
        pcm = wav.readframes(wav.getnframes())

    # LAME accepts signed 16-bit little-endian PCM. The Explorer exports PCM-24.
    pcm = pcm_to_16_bit(pcm, sample_width)

    encoder = lameenc.Encoder()
    encoder.set_in_sample_rate(sample_rate)
    encoder.set_channels(channels)
    encoder.set_bit_rate(bit_rate)
    encoder.set_quality(2)
    return encoder.encode(pcm) + encoder.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--destination", type=Path, default=DEFAULT_DESTINATION)
    parser.add_argument("--bit-rate", type=int, default=192, choices=(128, 160, 192, 256, 320))
    parser.add_argument("--force", action="store_true", help="Replace existing pre-test stimulus files.")
    args = parser.parse_args()

    missing = [args.source / name for name in SOURCE_FILES.values() if not (args.source / name).is_file()]
    if missing:
        raise SystemExit("Missing Explorer renders:\n" + "\n".join(f"  {path}" for path in missing))

    encoded = {
        target_name: encode_mp3(args.source / source_name, args.bit_rate)
        for target_name, source_name in SOURCE_FILES.items()
    }
    for base_number in range(1, 5):
        base_directory = args.destination / f"base_{base_number:02d}"
        base_directory.mkdir(parents=True, exist_ok=True)
        for target_name, payload in encoded.items():
            target = base_directory / target_name
            if target.exists() and not args.force:
                raise SystemExit(f"Refusing to replace {target}; rerun with --force.")
            target.write_bytes(payload)

    print(
        f"Wrote {len(SOURCE_FILES) * 4} MP3 files at {args.bit_rate} kbps from "
        f"{len(SOURCE_FILES)} Harmonic Drone renders."
    )


if __name__ == "__main__":
    main()

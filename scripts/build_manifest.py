"""Import the loudness-matched Explorer exports used by the V2 protocol."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import wave

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_OUTPUTS = ROOT.parent / "stimulus-pre-test" / "outputs"
ENDPOINTS = ORIGINAL_OUTPUTS / "explorer-v2-selectivity-2026-12-09"
EVALUATIONS = ORIGINAL_OUTPUTS / "explorer-v2-evaluations-2026-12-09"
BRIGHTNESS = ORIGINAL_OUTPUTS / "explorer-v2-brightness-half-noise"
DESTINATION = ROOT / "_static/stimuli/v2"
DIMENSIONS = ("pitch", "brightness", "roughness", "noisiness", "pulse_frequency")
SETTINGS = {
    "resonant": {
        "base_id": "base_01", "label": "Resonant Body Drone", "pulse_depth": .30,
        "levels": [[-5, 1, 7], [-7, 0, 7], [0, .35, 1], ["no added noise", 20, 0], [.5, 2, 5]],
    },
    "amb_1": {
        "base_id": "base_03", "label": "amb_1", "pulse_depth": .25,
        "levels": [[-5, 1, 7], [-6, 0, 6], [0, .35, 1], ["no added noise", 20, 10], [.5, 2, 5]],
    },
}
UNITS = ("semitones from original", "dB/oct", "AM depth", "dB HNR", "Hz")


def manifest_rows(folder):
    return json.loads((folder / "v2_export_manifest.json").read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def import_audio(folder, row, checksums, expected=None, suffix=""):
    filename = row["filename"]
    source = folder / "audio" / filename
    checksum = digest(source)
    if expected is not None and checksum != expected:
        raise ValueError(f"{filename} differs from the analyzed WAV")
    with wave.open(str(source), "rb") as clip:
        if (clip.getnchannels(), clip.getsampwidth(), clip.getframerate(), clip.getnframes()) != (1, 3, 48000, 576000):
            raise ValueError(f"{filename} is not a 12-second, 24-bit mono WAV at 48 kHz")
    if abs(row["loudness"] - 6) > .03 or "limited" in row["status"]:
        raise ValueError(f"{filename} did not reach the 6-sone target")
    published_filename = f"{Path(filename).stem}{suffix}.wav"
    href = f"stimuli/v2/{published_filename}"
    checksums[href] = checksum
    shutil.copyfile(source, DESTINATION / published_filename)
    return href


def main():
    DESTINATION.mkdir(parents=True, exist_ok=True)
    endpoints = {(row["base"], row["characteristic"], row["endpoint"]): row for row in manifest_rows(ENDPOINTS)}
    evaluations = {row["base"]: row for row in manifest_rows(EVALUATIONS)}
    brightness = {(row["base"], row["endpoint"]): row for row in manifest_rows(BRIGHTNESS)
                  if row["characteristic"] == "brightness"}
    if set(brightness) != {(base, endpoint) for base in SETTINGS for endpoint in ("low", "high")}:
        raise ValueError("Expected the four revised brightness endpoints")
    with (ENDPOINTS / "v2_endpoint_measurements.csv").open(encoding="utf-8-sig", newline="") as stream:
        analyzed = {row["wav_filename"]: row["wav_sha256"] for row in csv.DictReader(stream)}
    if len(endpoints) != 22 or set(evaluations) != set(SETTINGS) or len(analyzed) != 22:
        raise ValueError("Expected 22 analyzed endpoint/reference clips and two base evaluation clips")
    manifest = {
        "version": "explorer-v2-2026-12-09-brightness-half-noise",
        "bases": {},
        "stimuli": [],
        "practice": {
            "reference": "stimuli/practice/practice_a.mp3",
            "comparison": "stimuli/practice/practice_b.mp3",
        },
        "sha256_by_audio": {},
        "audio_provenance": {
            "explorer": "https://sonification-stimulus-explorer.sugarhousefield.chatgpt.site/v2/",
            "format": "WAV PCM24 mono 48 kHz",
            "duration_s": 12,
            "stationary_zwicker_target_sone": 6,
            "assumed_reference_spl_db": 60,
            "added_noise_brightness_tilt_scale": 0.5,
        },
    }
    checksums = manifest["sha256_by_audio"]
    for source_id, settings in SETTINGS.items():
        base = settings["base_id"]
        evaluation = evaluations[source_id]
        if evaluation["filename"] != f"explorer-v2-{source_id}-33111.wav":
            raise ValueError("Base evaluation does not use the specified settings")
        manifest["bases"][base] = {
            "label": settings["label"],
            "source": source_id,
            "audio": import_audio(EVALUATIONS, evaluation, checksums),
            "levels": dict(zip(DIMENSIONS, (3, 3, 1, 1, 1))),
        }
        row = endpoints[source_id, "reference", "reference"]
        reference = import_audio(ENDPOINTS, row, checksums, analyzed[row["filename"]])
        if source_id == "amb_1":
            manifest["volume_check"] = {"base_id": base, "audio": reference, "levels": dict.fromkeys(DIMENSIONS, 3)}
        for i, characteristic in enumerate(DIMENSIONS):
            export_name = "pulsation" if characteristic == "pulse_frequency" else characteristic
            values = settings["levels"][i]
            for endpoint, index in (("low", 0), ("high", 2)):
                row = endpoints[source_id, export_name, endpoint]
                if characteristic == "brightness":
                    revised = brightness[source_id, endpoint]
                    if revised["filename"] != row["filename"] or revised["settings"] != row["settings"]:
                        raise ValueError("Revised brightness settings differ from the study design")
                    clip = import_audio(BRIGHTNESS, revised, checksums, suffix="-noise-tilt50")
                else:
                    clip = import_audio(ENDPOINTS, row, checksums, analyzed[row["filename"]])
                manifest["stimuli"].append({
                    "base_id": base, "characteristic": characteristic, "endpoint": endpoint,
                    "reference_id": f"{base}_v2_reference", "baseline_audio": reference,
                    "stimulus_id": f"{base}_v2_{characteristic}_{endpoint}", "manipulated_audio": clip,
                    "reference_parameter_value": values[1], "actual_parameter_value": values[index],
                    "actual_parameter_unit": UNITS[i], "pulse_depth": settings["pulse_depth"],
                })
    if len(checksums) != 24:
        raise ValueError("Imported WAVs are not unique")
    (ROOT / "stimulus_test/manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

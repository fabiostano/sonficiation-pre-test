import {readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const [requestPath] = process.argv.slice(2);
const {dist, work, sources} = JSON.parse(readFileSync(requestPath, 'utf8'));
const fromDist = name => import(pathToFileURL(join(dist, name)));
const {encodePCM24} = await fromDist('synthesis.mjs');
const {prepareSource, renderSource, SOURCE_REFERENCE} = await fromDist('source-audio.mjs');
const {createExplorerDrone, renderExplorerDrone} = await fromDist('explorer-drone.mjs');
const live = JSON.parse(readFileSync(join(dist, 'data/live.json'), 'utf8'));
live.base_config.carrier.duration_s = 4;
live.base_config.carrier.fade_s = .15;

const controls = [
  ['pitch', 'pitch_shift_semitones', 'semitones'],
  ['brightness', 'brightness_tilt_db_oct', 'dB/oct'],
  ['roughness', 'added_fast_am_depth', 'AM depth'],
  ['noisiness', 'added_noise_hnr_db', 'dB HNR'],
  ['pulse_frequency', 'slow_am_hz', 'Hz'],
];
const manifest = {version: 'shared-effects-3.0.0', bases: {}, stimuli: [],
  practice: {reference: 'stimuli/pilot/practice_a.mp3', comparison: 'stimuli/pilot/practice_b.mp3'}};

function save(stem, wav) {
  writeFileSync(join(work, stem + '.wav'), new Uint8Array(wav));
  return 'stimuli/pilot/' + stem + '.mp3';
}

sources.forEach(({id, label, algorithm, samplesPath, metadata, recording}) => {
  let render;
  if (algorithm) {
    const drone = createExplorerDrone(live, algorithm);
    render = selection => renderExplorerDrone(selection, drone);
  } else {
    const raw = readFileSync(samplesPath), view = new DataView(raw.buffer, raw.byteOffset, raw.length);
    const samples = Float64Array.from({length: raw.length / 8}, (_, i) => view.getFloat64(i * 8, true));
    const source = prepareSource(samples, metadata);
    render = selection => renderSource(selection, source, {fadeSeconds: .15});
  }
  const evaluationLevels = [3, 3, 1, 1, 1];
  const evaluation = render(evaluationLevels.map(level => level - 1));
  manifest.bases[id] = {label, audio: save(id + '_evaluation', evaluation.wav),
    source: recording ?? algorithm,
    levels: Object.fromEntries(controls.map(([key], index) => [key, evaluationLevels[index]]))};
  if (recording === 'stim_amb_1.mp3') {
    const levels = Object.fromEntries(controls.map(([key]) => [key, 3]));
    manifest.volume_check = {base_id: id, levels,
      audio: save('volume_check_amb_1', render(controls.map(() => 2)).wav)};
  }
  const shared = render([...SOURCE_REFERENCE]);
  const sharedPath = save(id + '_reference', shared.wav);
  controls.forEach(([characteristic, field, unit], index) => {
    const referenceSelection = [...SOURCE_REFERENCE];
    // Roughness needs an interior reference for genuine low and high trials.
    if (characteristic === 'roughness') referenceSelection[index] = 2;
    const reference = characteristic === 'roughness' ? render(referenceSelection) : shared;
    const referenceId = characteristic === 'roughness' ? id + '_roughness_reference' : id + '_reference';
    const referencePath = characteristic === 'roughness' ? save(referenceId, reference.wav) : sharedPath;
    for (const [endpoint, value] of [['low', 0], ['high', 4]]) {
      const selection = [...referenceSelection];
      selection[index] = value;
      const result = render(selection);
      const stimulusId = id + '_' + characteristic + '_' + endpoint;
      manifest.stimuli.push({base_id: id, characteristic, endpoint, reference_id: referenceId,
        baseline_audio: referencePath, stimulus_id: stimulusId, manipulated_audio: save(stimulusId, result.wav),
        reference_parameter_value: reference.controls[field],
        actual_parameter_value: result.controls[field] ?? 'no added noise', actual_parameter_unit: unit});
    }
  });
});

for (const [name, pitch] of [['practice_a', 440], ['practice_b', 660]]) {
  const tone = Float64Array.from({length: 2 * 48000}, (_, i) =>
    .09 * Math.sin(2 * Math.PI * pitch * i / 48000) * Math.min(1, i / 4800, (95999 - i) / 4800));
  save(name, encodePCM24(tone, 48000));
}
writeFileSync(join(work, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');

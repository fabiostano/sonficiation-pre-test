# Acoustic magnitude estimation pretest V2

The only session configuration is **Acoustic magnitude estimation pre-test V2**. All participants hear the same twenty comparisons, two identical-audio checks, and one spoken check. Each completes one base evaluation after each block. After both blocks, one of the twenty comparisons is randomly selected for a repeat. The export marks it as `endpoint=repeat` and links it to the original via `repeat_of_trial_index`. The repeated estimate does not affect completion eligibility.

| Treatment group | Presentation order |
|---|---|
| 1 | amb_1 → Resonant Body Drone |
| 2 | Resonant Body Drone → amb_1 |

After consent and a successful equipment check, oTree assigns the next eligible participant to the group with fewer assignments and randomizes ties. The assignment persists and is exported as `treatment_group` and `base_order`. The admin Report shows assignments and completions per group.

Headphones are required. The equipment page records `browser_audio_output` as a coarse category when the browser exposes a label for its default output. It does not collect device names or IDs, request microphone access, or use the category to decide eligibility. The volume check asks participants to set their own device volume to a clear, comfortable level and keep that setting.

The Headphone check presents four quietest-of-three trials, adapted from [Woods et al. (2017)](https://doi.org/10.3758/s13414-017-1361-2). Participants play three separate tones in each round and select the quietest. The score and trial count appear as `participant.headphone_screen_score` and `participant.headphone_screen_trial_count` in the wide export, and without the `participant.` prefix in the stimulus test custom export. The pilot shows the score. Participants continue regardless of their score.

## Local test

Run from this directory with the dependencies in `requirements.txt` installed.

```powershell
python -m stimulus_test.validate --prepare
otree devserver 8007
```

Open [the demo session](http://127.0.0.1:8007/demo/stimulus_pretest_v2). It includes two participants and accepts test IDs. From the parent workspace, run the pretest from its own directory so oTree uses its own SQLite database.

## Audio

The manifest records checksums for the 22 V2 WAVs used in the manipulation analysis and two evaluation WAVs. The volume check uses the amb_1 reference. The evaluation clips use Pitch and Brightness at Reference and Roughness, Noisiness and Pulse frequency at Low. The practice and spoken-check recordings come from the original pretest. Playback copies preserve the WAV and MP3 bytes.

Each submitted comparison exports `reference_listen_time_s` and `comparison_listen_time_s` for Sound A and Sound B. These fields sum playback time across starts and repeats. Pauses and buffering are excluded.

On the production server, use **Sessions → Report → Download trial data (CSV)** to download the current session's custom export directly over HTTP. The link requires an oTree admin login.

The standard wide oTree CSV is a fallback. Match entry `n` in `participant.trial_schedule` (starting at 1) to `stimulus_test.n.player.*`. The schedule includes the base, characteristic, endpoint, exact audio paths, parameter settings and original trial index for the repeat. Trial columns contain the estimates, playback totals, response times, discrimination and block-end ratings. `session.pretest` contains the manifest, audio checksums, cohort and pilot status. The headphone responses are in `intro.1.player.headphone_screen_answers`; headphone answer keys and the spoken check result have participant columns for new submissions. Older submissions still have the raw responses and any headphone scores recorded at the time.

## Collection

Use a separate oTree deployment and database for V2. The release check requires `OTREE_ADMIN_PASSWORD`, `OTREE_SECRET_KEY` and `DATABASE_URL`. The current Prolific codes are set in `settings.py`. For another study, `PRETEST_V2_RECRUITMENT_CONFIG_JSON` can override `prolific_completion_code` and `prolific_equipment_completion_code`. Create one session and send its shared start link to both groups.

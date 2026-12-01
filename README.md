# Acoustic magnitude estimation pre-test

Participants compare two of four base sounds. They complete five pairs of low and high acoustic comparisons per base, one identical-audio catch per base, and a base-sound evaluation after each block. The 20 scored comparisons ask about pitch, brightness, roughness, noisiness and pulse frequency. The predictor for the main study remains independent of these separate calibration data.

## Local pilot

Run from this directory with oTree 6 installed:

```powershell
otree devserver 8006
```

Open http://127.0.0.1:8006/demo/ and select the all-pairs session or a specific pair. Use the single-use participant link and a made-up Prolific ID. Use a separate database when upgrading from the old design. Keep earlier exports and databases with their original app version.

The bundled manifest uses the Resonant body drone, Harmonic drone, `amb_1`, and `rand_10`. The design uses four-second clips and separate synthetic practice tones. The volume check uses `amb_1` with all five controls at 3. Base evaluations use pitch and brightness at 3 and roughness, noisiness, and pulse frequency at 1. The roughness comparison reference uses 0.4 depth so both endpoints differ from it. To regenerate the audio with the Explorer environment and MP3 encoder:

```powershell
python scripts/prepare_pilot.py
python -m stimulus_test.validate --prepare
```

One full listen to each pilot clip totals approximately 3 minutes 10 seconds, including setup, practice and evaluations. Test the 5–8 minute target with human participants.

## Collection configuration

The default configuration balances all six unordered pairs. Six additional configurations (`pretest_01_02` through `pretest_03_04`) each fix the pair and balance its two presentation orders. They share the cohort quota with the all-pairs configuration. A custom `manifest_path` can point to another approved manifest with the same four base IDs and level schema.

Set `PRETEST_RECRUITMENT_CONFIG` to a JSON file on the deployment host or set the corresponding values in `settings.py`. Collection requires the following:

- `consent_text` contains the approved participant information, including the study team contact, expected duration and compensation.
- `privacy_notice` contains `version`, `controller`, `data_protection_officer`, `scope`, `legal_basis`, `recipients`, `transfers`, `retention`, `withdrawal`, and `supervisory_authority`. Use the institution's approved wording for this deployment and provide it before participants enter oTree. Cover the Prolific ID, ratings, playback logs, equipment screening, actual storage and recipients, and what the return codes disclose. Update the version when the notice changes. For KIT research, follow the [KIT data protection review procedure](https://www.ethik.kit.edu/276.php).
- The default Prolific codes are `C1DBVBSS` for standard completion and `C1MP2MZ0` for the €0.20 screen-out. Participants who decline consent or cannot switch to eligible equipment both use the screen-out route. Override the defaults for another recruitment study with `prolific_completion_code` and `prolific_equipment_completion_code`. Apply hearing eligibility through the Prolific prescreener. [Prolific custom screening](https://researcher-help.prolific.com/en/articles/445155-how-to-use-custom-screening-to-recruit-specific-participants)

Pass the Prolific participant ID as oTree's `participant_label` query parameter using Prolific's participant ID placeholder. The app requires manual entry if the link omits the label. The final page automatically returns participants to Prolific and provides a fallback button and code. Keep pre-test participants out of the main study recruitment pool.

- `participants_per_order=3` allocates six per unordered pair and 36 total. Increase the per-order quota to scale all 12 presentation orders. Use a single `allocation_cohort` across recruitment batches and a new cohort when the manifest changes.
- The oTree **Report** tab shows reserved, active, inactive, completed, screened-out and released places for each order. Screen-outs free their reservations. An inactive place keeps its reservation until a researcher releases it. This preserves the assigned trials when a participant refreshes or returns.
- From the project directory, `python scripts/manage_allocation.py PARTICIPANT_CODE released` frees an incomplete or unstarted place for replacement. Use `excluded` for an adjudicated exclusion and `restore` to reinstate a place if capacity allows. Run against the study database. For a local development server using in-memory SQLite, stop the server cleanly before making database changes.
- When a participant emails to withdraw, verify their request and look up their oTree participant code. Run `python scripts/manage_allocation.py PARTICIPANT_CODE withdraw --confirm-withdrawal` from the study directory. This erases their responses and Prolific ID from the active oTree database, excludes them from the acoustic export and frees the allocation. Apply the approved withdrawal procedure to exports, other copies and backups separately.
- `collect_discrimination` defaults to true and records overall perceived difference on a 1–5 scale, from no noticeable difference to a very large difference. Catch results remain in exports for review and never trigger automatic exclusion.

## Export and analysis

From oTree Data, export **stimulus_test** using its custom export. It contains the realized trial order, study and participant IDs, sound IDs, physical parameters, responses, playback counts, elapsed time, catch outcomes, and both base-sound ratings. Participants can enter an estimate after both sounds have started at least once. Playback counts survive reload in the same browser tab and are saved on successful submission. The response timer starts when the comparison is first displayed.

The second base evaluation leads directly to completion. The Prolific ID in the export can be used to match available participant information from Prolific.

```powershell
python scripts/analyze.py pretest-export.csv --output pretest-summary.json
```

The summary covers direction, unchanged and reversed responses, discrimination, magnitude distributions, medians with bootstrap intervals, geometric means of positive values, zero rates, and paired log symmetry. Specificity is summarized for historical records that contain it. Catch results and base evaluations are separate. The script uses completed, non-excluded collection cases by default. `--include-pilot` includes completed pilot cases for testing. Report the 80% directional screening criterion separately for each endpoint. Preserve zeros as raw estimates and handle them separately for logarithmic analysis. Semantic calibration in the main study can use positive acoustic estimates with stable nonzero log-ratios once the pre-test data are available.

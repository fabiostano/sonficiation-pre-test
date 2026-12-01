# Acoustic magnitude estimation pre-test

Participants compare two of four base sounds. They complete five pairs of low and high acoustic comparisons per base, one identical-audio catch per base, and a base-sound evaluation after each block. A spoken listening check follows the first base evaluation. The 20 scored comparisons ask about pitch, brightness, roughness, noisiness and pulse frequency. The predictor for the main study remains independent of these separate calibration data.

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

## Heroku deployment

Deploy this repository's `main` branch through the Heroku GitHub connection. Use the Python buildpack and attach a PostgreSQL database to the app. Heroku supplies `DATABASE_URL` for its PostgreSQL add-on.

Set `OTREE_ADMIN_PASSWORD` in the app's Config Vars for the `admin` login. Set `OTREE_SECRET_KEY` to a separate, stable random value. The startup command runs oTree's production server with study-only access and debug mode disabled. The release check verifies configuration, stimulus files and the database connection before the web dyno starts. It leaves existing data intact.

After deployment, log in as `admin`, create a collection session and use its participant start link on Prolific. Use the all-pairs configuration to balance the six pairs in one study. The default quota reserves up to 60 places across 12 presentation orders. Reserve replacements as needed for screen-outs.

## Collection configuration

The default configuration balances all six unordered pairs. Six additional configurations (`pretest_01_02` through `pretest_03_04`) each fix the pair and balance its two presentation orders. They share the cohort quota with the all-pairs configuration. A custom `manifest_path` can point to another approved manifest with the same four base IDs and level schema.

For overrides, set `PRETEST_RECRUITMENT_CONFIG_JSON` to a JSON object in Heroku Config Vars, or set `PRETEST_RECRUITMENT_CONFIG` to a local JSON file.

- Provide the approved study privacy information before participants open oTree. The study displays the participant information and consent text from `intro/Consent.html`. Update `consent_notice_version` when you revise the consent materials.
- The default Prolific codes are `C1JT8UF6` for standard completion and `CL286XZV` for screen-out. Participants who decline consent or cannot switch to eligible equipment both use the screen-out route. Existing sessions with the previous workspace's codes also return to the new workspace. Set `prolific_completion_code` and `prolific_equipment_completion_code` for other recruitment studies. Apply hearing eligibility through the Prolific prescreener. [Prolific custom screening](https://researcher-help.prolific.com/en/articles/445155-how-to-use-custom-screening-to-recruit-specific-participants)

Pass the Prolific participant ID as oTree's `participant_label` query parameter using Prolific's participant ID placeholder. The app requires manual entry if the link omits the label. The final page automatically returns participants to Prolific and provides a fallback button and code. Keep pre-test participants out of the main study recruitment pool.

### Targeted top-up

Pause recruitment on the original link before using this mode. In **Create session**, choose **Acoustic magnitude estimation pre-test (targeted top-up)** and set the number of participants to 60. The session config activates targeted allocation automatically. Keep the same `allocation_cohort`, and set `top_up_target_per_order` to 3. Enter any adjudicated exclusions in `top_up_exclude_participant_codes` as comma-separated oTree participant codes.

The **Report** tab lists completed, still needed, held and available counts for every presentation order. It counts eligible All pairs and targeted top-up completions across the cohort and applies the selected exclusions. Use the new session's shared start link for Prolific. The number of oTree records is a buffer for starts. Use the total still needed in the report to size Prolific recruitment.

The app randomly chooses one available place after the participant consents and confirms eligible equipment. Returning to the same participant link retains the assigned order. An abandoned assignment becomes available to a replacement after `incomplete_after_minutes` of inactivity. A participant whose place was released sees a notice if they return. The completed target is independent of the number of visits to the consent page.

For the final two completions, **Acoustic magnitude estimation pre-test (amb_1 → rand_10)** assigns only that order. With the default target of three, the Report tab shows how many are still needed. If the exclusions field is blank, the config takes the exclusions from the most recent general top-up session in the same cohort.

- For standard allocation, `participants_per_order=5` allocates up to 10 places per unordered pair and 60 total. Quotas include existing reservations in the same cohort. Increase the per-order quota to scale all 12 presentation orders. Use a single `allocation_cohort` across recruitment batches and a new cohort when the manifest changes.
- The standard allocation **Report** tab shows reserved, active, inactive, completed, screened-out and released places. Screen-outs free their reservations. Inactive places in standard allocation keep their reservations until a researcher releases them.
- From the project directory, `python scripts/manage_allocation.py PARTICIPANT_CODE released` frees an incomplete or unstarted place for replacement. Use `excluded` for an adjudicated exclusion and `restore` to reinstate a place if capacity allows. Run against the study database. For a local development server using in-memory SQLite, stop the server cleanly before making database changes.
- When a participant emails to withdraw, verify their request and look up their oTree participant code. Run `python scripts/manage_allocation.py PARTICIPANT_CODE withdraw --confirm-withdrawal` from the study directory. This erases their responses and Prolific ID from the active oTree database, excludes them from the acoustic export and frees the allocation. Apply the approved withdrawal procedure to exports, other copies and backups separately.
- `collect_discrimination` defaults to true and records overall perceived difference on a 1–5 scale, from no noticeable difference to a very large difference. Catch results remain in exports for review and never trigger automatic exclusion.

## Export and analysis

From oTree Data, export **stimulus_test** using its custom export. It contains the realized trial order, study and participant IDs, sound IDs, physical parameters, responses, playback counts, elapsed time, catch outcomes, and both base-sound ratings. Participants can enter an estimate after both sounds have started at least once. Playback counts survive reload in the same browser tab and are saved on successful submission. The response timer starts when the comparison is first displayed.

The second base evaluation leads directly to completion. The Prolific ID in the export can be used to match available participant information from Prolific.

The export records the spoken listening check response and its pass flag on the first base evaluation row. The result is available for review and does not change the participant's study flow or completion route.

```powershell
python scripts/analyze.py pretest-export.csv --output pretest-summary.json
```

The summary covers direction, unchanged and reversed responses, discrimination, magnitude distributions, medians with bootstrap intervals, geometric means of positive values, zero rates, and paired log symmetry. Specificity is summarized for historical records that contain it. Catch results and base evaluations are separate. The script uses completed, non-excluded collection cases by default. `--include-pilot` includes completed pilot cases for testing. Report the 80% directional screening criterion separately for each endpoint. Preserve zeros as raw estimates and handle them separately for logarithmic analysis. Semantic calibration in the main study can use positive acoustic estimates with stable nonzero log-ratios once the pre-test data are available.

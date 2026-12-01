"""Optional real-browser pilot test. Requires Playwright, Chrome and the local pilot server."""

import argparse
from time import monotonic

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8006/demo/stimulus_pretest')
    parser.add_argument('--executable')
    args = parser.parse_args()
    start = monotonic()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.executable, **({} if args.executable else {'channel': 'chrome'}))
        page = browser.new_page()
        page.goto(args.url)
        page.locator('a[href*="InitializeParticipant"]').first.evaluate('a => location.assign(a.href)')
        page.locator('input[name=consent][value=yes]').check()
        page.get_by_role('button', name='Continue', exact=True).click()
        expect(page.get_by_text('Study privacy notice')).to_have_count(0)
        expect(page.locator('input[name^=hearing_]')).to_have_count(0)
        page.locator('input[name=prolific_id]').fill('browser-pilot')
        page.locator('input[name=audio_setup][value=headphones]').check()
        page.get_by_role('button', name='Continue', exact=True).click()
        page.get_by_role('button', name='Continue', exact=True).click()
        practice_estimate = page.locator('input[name=practice_magnitude]')
        expect(practice_estimate).to_be_disabled()
        page.get_by_role('button', name='Play Sound A').click()
        expect(page.locator('input[name=reference_playbacks]')).to_have_value('1')
        expect(practice_estimate).to_be_disabled()
        page.get_by_role('button', name='Play Sound B').click()
        expect(practice_estimate).to_be_enabled()
        practice_estimate.fill('150')
        page.get_by_role('button', name='Begin comparisons').click()
        for index in range(1, 23):
            expect(page.locator('.trial-progress')).to_contain_text(f'Comparison {index} of 22')
            estimate = page.locator('input[name=magnitude_estimate]')
            expect(estimate).to_be_disabled()
            for label, field in [('Sound B', 'comparison_playbacks'), ('Sound A', 'reference_playbacks')]:
                page.get_by_role('button', name=f'Play {label}').click()
                expect(page.locator(f'input[name={field}]')).to_have_value('1')
                if label == 'Sound B':
                    expect(estimate).to_be_disabled()
            expect(estimate).to_be_enabled()
            if index == 1:
                page.reload()
                expect(page.locator('input[name=reference_playbacks]')).to_have_value('1')
                expect(page.locator('input[name=comparison_playbacks]')).to_have_value('1')
                expect(estimate).to_be_enabled()
                page.set_viewport_size({'width': 390, 'height': 844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('input[name=magnitude_estimate]').fill('0' if index == 1 else '100')
            expect(page.locator('.characteristic-help')).to_have_js_property('tagName', 'P')
            expect(page.locator('input[name=discrimination]')).to_have_count(5)
            page.locator('input[name=discrimination][value="3"] + label').click()
            expect(page.locator('input[name=unintended_changes]')).to_have_count(0)
            page.get_by_role('button', name='Continue', exact=True).click()
            if index in (11, 22):
                page.get_by_role('button', name='Play Base sound').click()
                expect(page.get_by_role('button', name='Pause Base sound')).to_have_attribute('aria-pressed', 'true')
                for field in ('pleasantness', 'annoyance', 'comfort'):
                    page.locator(f'input[name={field}][value="3"] + label').click()
                if index == 11:
                    page.get_by_role('button', name='Play Instruction').click()
                    expect(page.get_by_role('button', name='Pause Instruction')).to_have_attribute('aria-pressed', 'true')
                    page.get_by_label('Type the word requested in the audio').fill('garden')
                page.get_by_role('button', name='Finish study' if index == 22 else 'Continue', exact=True).click()
        page.wait_for_url('**/ThankYou/**')
        expect(page.get_by_text('Your answers have been recorded.')).to_be_visible()
        browser.close()
    print(f'Complete automated pilot passed in {monotonic()-start:.1f}s. Timing excludes normal listening and decision time.')


if __name__ == '__main__':
    main()

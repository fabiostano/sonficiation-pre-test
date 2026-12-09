'use strict';

(() => {
    const form = document.getElementById('form');
    let submitted = false;

    const playback = document.querySelector('[data-playback-key]');
    const countFields = playback ? [...playback.querySelectorAll('input[type=hidden]')] : [];
    const key = playback ? 'pretest-playbacks:' + playback.dataset.playbackKey : '';
    const estimateGate = playback?.querySelector('[data-estimate-gate]');
    const estimateSlider = playback?.querySelector('.me-slider');
    const estimateInput = estimateGate?.querySelector('input');
    if (estimateInput) estimateInput.min = '0';
    const playbackHint = playback?.querySelector('[data-playback-hint]');
    const listenTimeFields = new Map(
        [...document.querySelectorAll('[data-listen-time-for]')].map(field => [field.dataset.listenTimeFor, field])
    );
    const flushListenTimes = [];
    let counts = [0, 0];
    const updateEstimate = () => {
        const locked = Boolean(estimateGate && counts.some(count => count < 1));
        if (estimateGate) estimateGate.disabled = locked;
        if (estimateSlider) estimateSlider.disabled = locked;
        if (playbackHint) playbackHint.hidden = !locked;
        form?.querySelectorAll('button[type=submit]').forEach(button => { button.disabled = submitted || locked; });
    };
    if (playback) {
        try {
            const stored = JSON.parse(sessionStorage.getItem(key));
            if (Array.isArray(stored) && stored.length === 2 &&
                    stored.every(count => Number.isSafeInteger(count) && count >= 0)) counts = stored;
        } catch {}
        countFields.forEach((field, index) => { field.value = counts[index]; });
        updateEstimate();
    }

    const players = [...document.querySelectorAll('audio')];
    for (const audio of players) {
        let countNextStart = false;
        const card = audio.closest('.audio-card');
        const index = countFields.findIndex(field => field.name === card?.dataset.playbackField);
        const button = card?.querySelector('[data-play]');
        const name = button?.lastElementChild.textContent.trim();
        const restartOnClick = card?.hasAttribute('data-restart-on-click');
        const listenField = listenTimeFields.get(card?.dataset.playbackField);
        const setPlaying = active => {
            if (!button) return;
            button.setAttribute('aria-pressed', String(active));
            const action = active ? (restartOnClick ? 'Replay ' : 'Pause ') : 'Play ';
            button.setAttribute('aria-label', action + name);
        };
        const showError = () => {
            audio.dataset.failed = 'true';
            const message = card?.querySelector('.audio-error');
            if (message) message.hidden = false;
        };
        audio.addEventListener('play', () => {
            countNextStart = true;
            for (const other of players) if (other !== audio) other.pause();
        });
        audio.addEventListener('playing', () => {
            setPlaying(true);
            if (countNextStart && countFields[index]) {
                countFields[index].value = ++counts[index];
                try { sessionStorage.setItem(key, JSON.stringify(counts)); } catch {}
                updateEstimate();
            }
            countNextStart = false;
        });
        for (const event of ['pause', 'ended', 'waiting', 'error']) {
            audio.addEventListener(event, () => setPlaying(false));
        }
        if (listenField) {
            const listenKey = `${key}:${listenField.name}`;
            let total = 0;
            let lastPosition = null;
            try {
                const stored = Number(sessionStorage.getItem(listenKey));
                if (Number.isFinite(stored) && stored >= 0) total = stored;
            } catch {}
            listenField.value = total.toFixed(3);

            const updateListenTime = () => {
                if (lastPosition === null || audio.seeking) return;
                const position = audio.currentTime;
                total += Math.max(0, position - lastPosition);
                lastPosition = position;
                listenField.value = total.toFixed(3);
                try { sessionStorage.setItem(listenKey, String(total)); } catch {}
            };
            const stopTiming = () => {
                updateListenTime();
                lastPosition = null;
            };
            const startTiming = () => { lastPosition ??= audio.ended ? 0 : audio.currentTime; };
            button?.addEventListener('click', () => {
                if (audio.paused) startTiming();
            });
            for (const event of ['play', 'playing']) {
                audio.addEventListener(event, startTiming);
            }
            for (const event of ['timeupdate', 'waiting']) {
                audio.addEventListener(event, updateListenTime);
            }
            for (const event of ['pause', 'ended', 'error', 'seeking']) {
                audio.addEventListener(event, stopTiming);
            }
            audio.addEventListener('seeked', () => {
                if (!audio.paused && audio.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA) {
                    lastPosition = audio.currentTime;
                }
            });
            flushListenTimes.push(updateListenTime);
            window.addEventListener('pagehide', stopTiming);
        }
        audio.addEventListener('error', showError);
        audio.querySelectorAll('source').forEach(source => source.addEventListener('error', showError));
        if (button) {
            button.addEventListener('click', async () => {
                if (restartOnClick) audio.currentTime = 0;
                else if (!audio.paused) return audio.pause();
                try { await audio.play(); }
                catch (error) { if (error.name !== 'AbortError') showError(); }
            });
            button.hidden = false;
            audio.hidden = true;
        }
    }

    if (form) form.addEventListener('submit', event => {
        if (submitted || estimateGate?.disabled) { event.preventDefault(); return; }
        if (document.querySelector('audio[data-failed=true]')) {
            event.preventDefault();
            document.querySelector('.audio-error:not([hidden])').scrollIntoView({block: 'center'});
            return;
        }
        flushListenTimes.forEach(update => update());
        submitted = true;
        updateEstimate();
    });
    window.addEventListener('pageshow', () => {
        submitted = false;
        updateEstimate();
    });
    const redirect = document.querySelector('[data-prolific-redirect]');
    if (redirect) window.setTimeout(() => window.location.replace(redirect.href), 5000);
})();

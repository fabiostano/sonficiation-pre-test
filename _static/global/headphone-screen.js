(() => {
    const trials = [...document.querySelectorAll('[data-headphone-trial]')];
    const field = document.querySelector('input[name="headphone_screen_answers"]');
    const next = document.getElementById('headphone-screen-next');
    const submit = document.getElementById('headphone-screen-submit');
    if (!trials.length || !field || !next || !submit) return;
    let activeRound = 0;

    function updateControls() {
        const answers = trials.map(trial => trial.querySelector('input:checked')?.value || '');
        const lastRound = activeRound === trials.length - 1;
        const ready = lastRound && answers.every(Boolean);
        field.value = ready ? answers.join('') : '';
        next.hidden = lastRound;
        next.disabled = !answers[activeRound];
        submit.hidden = !lastRound;
        submit.disabled = !ready;
    }

    for (const trial of trials) {
        trial.addEventListener('change', updateControls);
    }
    next.addEventListener('click', () => {
        const previous = trials[activeRound];
        for (const tone of previous.querySelectorAll('audio')) tone.pause();
        previous.hidden = true;
        const current = trials[++activeRound];
        current.hidden = false;
        updateControls();
        current.querySelector('[data-play]').focus();
    });
    field.form.addEventListener('submit', event => {
        if (!field.value) event.preventDefault();
    }, {capture: true});
    window.addEventListener('pageshow', updateControls);
    updateControls();
})();

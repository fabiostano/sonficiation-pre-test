'use strict';

for (const comparison of document.querySelectorAll('[data-me-comparison]')) {
    const slider = comparison.querySelector('.me-slider');
    const estimate = comparison.querySelector('.me-value input');
    const box = comparison.querySelector('.me-comparison-controls');
    const grip = box.querySelector('.me-drag-grip');
    const minimum = Number(slider.min);
    const maximum = Number(slider.max);
    const reference = Number(slider.dataset.reference);
    const endRatio = 5;
    const estimateAt = position =>
        Math.round(reference * endRatio ** (position / maximum));
    const sliderPositionFor = value =>
        maximum * Math.log(Math.max(value, reference / endRatio) / reference) / Math.log(endRatio);

    estimate.type = 'number';
    estimate.step = '1';
    estimate.inputMode = 'numeric';
    estimate.autocomplete = 'off';
    const updatePosition = () => {
        const position = slider.valueAsNumber;
        comparison.style.setProperty('--comparison-position', String((position - minimum) / (maximum - minimum)));
        slider.setAttribute('aria-valuetext', String(estimateAt(position)));
    };
    const syncFromEstimate = () => {
        slider.value = Number.isFinite(estimate.valueAsNumber) ? String(sliderPositionFor(estimate.valueAsNumber)) : '0';
        updatePosition();
    };
    const syncFromSlider = () => {
        if (slider.disabled) return;
        estimate.value = String(estimateAt(slider.valueAsNumber));
        updatePosition();
    };

    let drag;
    grip.addEventListener('pointerdown', event => {
        if (slider.disabled || event.button !== 0 || drag) return;
        const distance = box.parentElement.clientWidth - box.offsetWidth;
        if (distance <= 0) return;
        grip.setPointerCapture(event.pointerId);
        drag = {
            id: event.pointerId,
            startX: event.clientX,
            startValue: slider.valueAsNumber,
            unitsPerPixel: (maximum - minimum) / distance,
        };
    });
    grip.addEventListener('pointermove', event => {
        if (drag?.id !== event.pointerId || slider.disabled) return;
        const value = drag.startValue + (event.clientX - drag.startX) * drag.unitsPerPixel;
        slider.value = String(value);
        syncFromSlider();
    });
    grip.addEventListener('lostpointercapture', event => {
        if (drag?.id === event.pointerId) drag = undefined;
    });

    estimate.addEventListener('input', syncFromEstimate);
    slider.addEventListener('input', syncFromSlider);
    slider.addEventListener('change', syncFromSlider);
    slider.addEventListener('keydown', event => {
        const increment = {ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1}[event.key];
        if (!increment || slider.disabled) return;
        event.preventDefault();
        slider.value = String(sliderPositionFor(estimateAt(slider.valueAsNumber) + increment));
        syncFromSlider();
    });
    slider.addEventListener('click', () => {
        if (!estimate.value && !estimate.validity.badInput) syncFromSlider();
    });
    window.addEventListener('pageshow', syncFromEstimate);
    syncFromEstimate();
}

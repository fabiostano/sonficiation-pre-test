(() => {
    const field = document.querySelector('input[name="browser_audio_output"]');
    const audio = document.querySelector('.volume-check audio');
    const devices = navigator.mediaDevices;
    if (!field || !audio || !devices?.enumerateDevices) return;

    let revision = 0;
    async function recordOutput() {
        const request = ++revision;
        try {
            const outputs = (await devices.enumerateDevices()).filter(device => device.kind === 'audiooutput');
            if (request !== revision) return;
            const sink = audio.sinkId || 'default';
            const output = outputs.find(device => device.deviceId === sink);
            if (!outputs.length) field.value = 'output_not_exposed';
            else if (!output) field.value = 'default_unknown';
            else if (!output.label) field.value = 'label_hidden';
            else if (/headphones?|headsets?|earbuds?|earphones?|airpods?|kopfhörer/i.test(output.label)) {
                field.value = 'headphones_label';
            } else if (/speakers?|loudspeakers?|lautsprecher/i.test(output.label)) {
                field.value = 'speakers_label';
            } else field.value = 'other_label';
        } catch {
            if (request === revision) field.value = 'unavailable';
        }
    }

    audio.addEventListener('play', recordOutput);
    devices.addEventListener?.('devicechange', recordOutput);
    recordOutput();
})();

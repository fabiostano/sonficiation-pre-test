"""Neutral descriptions and the two V2 presentation orders."""

BASE_IDS = ('base_01', 'base_03')
TREATMENT_ORDERS = {
    1: ('base_03', 'base_01'),
    2: ('base_01', 'base_03'),
}
ENDPOINTS = ('low', 'high')
REFERENCE_MAGNITUDE = 100

CHARACTERISTICS = {
    'pitch': dict(label='Pitch', question='How high is the pitch of Sound B compared with Sound A?',
                  lower='Lower pitch', higher='Higher pitch',
                  explanation='Pitch is how high or low a sound seems, like a note on a piano.'),
    'brightness': dict(label='Brightness', question='How bright does Sound B sound compared with Sound A?',
                       lower='Darker or more muffled', higher='Brighter or sharper',
                       explanation='Brightness describes how dark and muffled or bright and sharp the sound seems.'),
    'roughness': dict(label='Roughness', question='How rough does Sound B sound compared with Sound A?',
                      lower='Smoother', higher='Rougher',
                      explanation='Roughness is a smooth versus raspy or buzzing texture from very fast fluctuations. Listen for the texture rather than a hiss or a beat you could count.'),
    'noisiness': dict(label='Noisiness', question='How noisy does Sound B sound compared with Sound A?',
                      lower='Less noise-like', higher='More noise-like',
                      explanation='Noisiness is how much of what you hear sounds like a hiss or rush rather than a clear tone.'),
    'pulse_frequency': dict(label='Pulse frequency', question='How fast does Sound B pulsate compared with Sound A?',
                            lower='Slower pulses', higher='Faster pulses',
                            explanation='Pulse frequency is how slowly or rapidly distinct beats or swells repeat.'),
}

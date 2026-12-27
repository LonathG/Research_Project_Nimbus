"""Makes the dragon flyover sounds from scratch, so there is no licence to clear.
Usage: python make_dragon_sounds.py <output folder>   (needs numpy and scipy)"""
import sys, os, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, sosfiltfilt

SR = 48000
rng = np.random.default_rng(11)

def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], 'band', fs=SR, output='sos'), x)

def lp(x, hi, order=2):
    return sosfilt(butter(order, hi, 'low', fs=SR, output='sos'), x)

def env(t, attack, hold, release):
    e = np.minimum(1, t / attack)
    return e * np.where(t < attack + hold, 1, np.exp(-(t - attack - hold) / release))

def room(x, seconds, wet):
    n = int(seconds * SR); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 5 / seconds)
    ir = lp(ir, 3000)
    w = np.convolve(x, ir)[:len(x) + n]
    w = np.pad(w, (0, len(x) + n - len(w)))
    y = np.concatenate([x, np.zeros(n)])
    return y / np.abs(y).max() + wet * w / np.abs(w).max()

def roar(seconds=3.2):
    """A big growl: a rough low voice with a rising then falling pitch, through mouth-like resonances."""
    t = np.arange(int(seconds * SR)) / SR
    u = t / seconds
    f0 = 58 + 55 * np.sin(np.pi * np.minimum(1, u * 1.25)) ** 1.5 - 10 * u   # swells up, then sags
    f0 = f0 * (1 + 0.04 * np.sin(2 * np.pi * 7.5 * t) + 0.03 * lp(rng.standard_normal(len(t)), 30) * 8)
    ph = 2 * np.pi * np.cumsum(f0) / SR
    voice = sum(np.sin(k * ph + rng.random() * 6) / k ** 0.9 for k in range(1, 40))
    voice *= 1 + 0.6 * lp(rng.standard_normal(len(t)), 60) * 6           # rough, uneven throat
    breath = rng.standard_normal(len(t))
    src = voice / np.abs(voice).max() + 0.35 * breath
    out = sum(a * bp(src, f * 0.8, f * 1.25) for f, a in ((180, 1.0), (420, 0.8), (900, 0.45), (2100, 0.18)))
    out = np.tanh(out / np.abs(out).max() * 2.5)                          # gritty
    out += 0.6 * lp(voice / np.abs(voice).max(), 160)                     # chest rumble
    out *= env(t, 0.25, seconds * 0.45, seconds * 0.22)
    return room(out, 1.6, 0.35)

def flap(seconds=0.55):
    """One heavy wing beat: a deep air thump with a leathery rustle."""
    t = np.arange(int(seconds * SR)) / SR
    air = lp(rng.standard_normal(len(t)), 420, 4) * env(t, 0.06, 0.05, 0.12)
    thump = np.sin(2 * np.pi * (48 * t - 18 * t * t)) * env(t, 0.03, 0.02, 0.09)
    rustle = bp(rng.standard_normal(len(t)), 900, 3500) * env(t, 0.02, 0.03, 0.05) * 0.25
    x = air / np.abs(air).max() + 0.8 * thump + rustle
    x[-960:] *= np.linspace(1, 0, 960)
    return x

def save(name, x, peak_db):
    x = x / np.abs(x).max() * 10 ** (peak_db / 20)
    wavfile.write(os.path.join(sys.argv[1], name + '.wav'), SR, (x * 32767).astype(np.int16))

os.makedirs(sys.argv[1], exist_ok=True)
save('Dragon_Roar', roar(), -1)
save('Dragon_Flap', flap(), -2)

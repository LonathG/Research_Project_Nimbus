"""Makes the dragon flyover sounds from two CC0 recordings on OpenGameArt, plus a synthesised pass-by whoosh.
  Roar: "CC0 Deep Monster Roar"  https://opengameart.org/content/cc0-deep-monster-roar  (monster_roar.wav)
  Flap: "Dragon Flap"            https://opengameart.org/node/129587                    (dragonflap.wav)
Both are CC0, so no credit is required.
Usage: python make_dragon_sounds.py <folder with the two downloads> <output folder>   (needs numpy and scipy)"""
import sys, os, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, resample_poly

SRC, OUT = sys.argv[1], sys.argv[2]
SR = 48000
rng = np.random.default_rng(5)

def load(name):
    sr, x = wavfile.read(os.path.join(SRC, name))
    x = x.astype(np.float64)
    if np.abs(x).max() > 2: x /= 32768.0
    if x.ndim > 1: x = x.mean(1)                    # played as a 3D source: mono
    g = np.gcd(sr, SR)
    return resample_poly(x, SR // g, sr // g)

def pitch(x, factor):
    """Lower (factor < 1) or raise the pitch by changing the playback rate; length changes with it."""
    return resample_poly(x, 1000, int(round(1000 * factor)))

def shelf_low(x, f, gain_db):
    lo = sosfilt(butter(2, f, 'low', fs=SR, output='sos'), x)
    return x + (10 ** (gain_db / 20) - 1) * lo

def hp(x, f): return sosfilt(butter(2, f, 'high', fs=SR, output='sos'), x)
def lp(x, f): return sosfilt(butter(2, f, 'low', fs=SR, output='sos'), x)

def fades(x, fin, fout):
    a, b = int(fin * SR), int(fout * SR)
    x = x.copy(); x[:a] *= np.linspace(0, 1, a) ** 2; x[-b:] *= np.linspace(1, 0, b) ** 2
    return x

def trim(x, threshold=0.02):
    e = np.abs(x) / np.abs(x).max()
    i = max(0, np.argmax(e > threshold) - int(0.01 * SR))
    j = len(x) - np.argmax(e[::-1] > threshold * 0.5)
    return x[i:j]

def air(x, seconds, wet):
    """A soft outdoor reflection tail, so the roar sounds big and far up, not close and dry."""
    n = int(seconds * SR); t = np.arange(n) / SR
    ir = lp(rng.standard_normal(n), 2500) * np.exp(-t * 4.5 / seconds)
    ir[:int(0.03 * SR)] = 0                         # first reflection after 30 ms
    w = np.convolve(x, ir)
    y = np.concatenate([x, np.zeros(len(w) - len(x))])
    return y / np.abs(y).max() + wet * w / np.abs(w).max()

def save(name, x, peak_db):
    x = x / np.abs(x).max() * 10 ** (peak_db / 20)
    wavfile.write(os.path.join(OUT, name + '.wav'), SR, (x * 32767).astype(np.int16))
    print(name, '%.2fs' % (len(x) / SR))

os.makedirs(OUT, exist_ok=True)

# ---- roar: the recording a little lower and heavier, with a sub layer an octave down and an outdoor tail
roar = trim(load('monster_roar.wav'))
main = pitch(roar, 0.88)
sub = lp(pitch(roar, 0.5), 140)[:len(main)]
sub = np.pad(sub, (0, len(main) - len(sub)))
r = hp(main, 35) + 0.45 * sub / np.abs(sub).max() * np.abs(main).max()
r = shelf_low(r, 180, 3.0)
r = np.tanh(r / np.abs(r).max() * 1.4) / np.tanh(1.4)   # gentle saturation: thicker, never clips
save('Dragon_Roar', fades(air(r, 1.8, 0.28), 0.02, 0.6), -1)

# ---- wing beats: the single flap, its peak 0.25 s in, in three slightly different sizes so repeats do not sound looped
flap = trim(load('dragonflap.wav'), 0.03)
peak = np.argmax(np.abs(lp(flap, 300)))
flap = flap[max(0, peak - int(0.25 * SR)):]
flap = shelf_low(hp(flap, 30), 150, 4.0)
for i, f in enumerate((0.92, 1.0, 1.07)):
    v = pitch(flap, f)
    save('Dragon_Flap_%d' % (i + 1), fades(v[:int(1.6 * SR)], 0.005, 0.35), -2 - i * 0.7)

# ---- pass-by whoosh: the air the body and wings push as the dragon goes over
n = int(3.0 * SR); t = np.arange(n) / SR
noise = rng.standard_normal(n)
sweep = np.exp(-((t - 1.3) / 0.55) ** 2)                 # swells as it passes overhead
lo = lp(noise, 220); mid = sosfilt(butter(2, [250, 900], 'band', fs=SR, output='sos'), noise)
w = lo / np.abs(lo).max() + 0.35 * mid / np.abs(mid).max() * np.exp(-((t - 1.25) / 0.3) ** 2)
save('Dragon_Whoosh', fades(w * sweep, 0.05, 0.4), -4)

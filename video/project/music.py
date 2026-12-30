"""Original soundtrack for the project video, synthesized from scratch (no samples, no loops from anywhere).
100 BPM, A minor, 48 bars + tail. Layers: pad, bass, arpeggio, lead, drums."""
import numpy as np, wave, sys

SR = 44100
BPM = 100
BEAT = 60 / BPM
BAR = 4 * BEAT
BARS = 48
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else BARS * BAR + 2.5
N = int(DUR * SR)
L = np.zeros(N); R = np.zeros(N)
rng = np.random.default_rng(7)

def hz(m): return 440 * 2 ** ((m - 69) / 12)
def env(n, a, d, s, r, sus_len):
    """ADSR envelope, lengths in seconds."""
    a, d, r = int(a * SR), int(d * SR), int(r * SR); hold = max(0, int(sus_len * SR) - a - d)
    e = np.concatenate([np.linspace(0, 1, a, False), np.linspace(1, s, d, False), np.full(hold, s), np.linspace(s, 0, r)])
    return e[:n] if len(e) >= n else np.pad(e, (0, n - len(e)))
def put(sig, t, pan=0.0, gain=1.0):
    i = int(t * SR); j = min(N, i + len(sig))
    if i >= N: return
    s = sig[: j - i] * gain
    L[i:j] += s * np.sqrt(0.5 * (1 - pan)); R[i:j] += s * np.sqrt(0.5 * (1 + pan))
def onepole(x, cutoff):
    """Simple low-pass filter."""
    a = np.exp(-2 * np.pi * cutoff / SR); y = np.empty_like(x); acc = 0.0
    # vectorised via lfilter-equivalent using scipy if present
    try:
        from scipy.signal import lfilter
        return lfilter([1 - a], [1, -a], x)
    except ImportError:
        for k in range(len(x)): acc = (1 - a) * x[k] + a * acc; y[k] = acc
        return y
def saw(f, n, phase=0):
    t = np.arange(n) / SR
    return 2 * ((f * t + phase) % 1) - 1

# chord progression: Am  F  C  G  |  Am  F  G  Em   (each chord one bar)
PROG = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62],
        [57, 60, 64], [53, 57, 60], [55, 59, 62], [52, 55, 59]]
ROOT = [45, 41, 48, 43, 45, 41, 43, 40]

# section flags per bar
def has(bar, part):
    if bar >= BARS: return False
    return {
        "pad": True,
        "arp": 2 <= bar < BARS - 2,
        "bass": 6 <= bar < BARS - 2,
        "kick": 8 <= bar < BARS - 4 and not (28 <= bar < 30),
        "hat": 8 <= bar < BARS - 4,
        "snare": 10 <= bar < BARS - 4 and not (28 <= bar < 30),
        "lead": (20 <= bar < 28) or (32 <= bar < 44),
    }[part]

for bar in range(BARS):
    t0 = bar * BAR; ch = PROG[bar % 8]; root = ROOT[bar % 8]
    # --- pad: detuned saws, low-passed, long attack
    n = int((BAR + 1.2) * SR)
    pad = sum(saw(hz(m) * d, n, rng.random()) for m in ch for d in (0.996, 1.004))
    pad = onepole(pad, 900) * env(n, 0.5, 0.4, 0.8, 1.2, BAR)
    put(pad, t0, pan=-0.25, gain=0.045); put(pad[::-1][::-1], t0 + 0.012, pan=0.25, gain=0.045)
    # --- arpeggio: plucked triangle, 8th notes up the chord
    if has(bar, "arp"):
        notes = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 12] * 2
        for k, m in enumerate(notes):
            n = int(0.5 * SR); t = np.arange(n) / SR
            tri = 2 * np.abs(2 * ((hz(m) * t) % 1) - 1) - 1
            sig = onepole(tri, 2600) * np.exp(-t * 7)
            put(sig, t0 + k * BEAT / 2, pan=0.35 if k % 2 else -0.35, gain=0.13)
    # --- bass: sine + soft saw, 8th-note pulse
    if has(bar, "bass"):
        for k in range(8):
            n = int(BEAT / 2 * 0.9 * SR); t = np.arange(n) / SR; f = hz(root - 12 + (12 if k == 7 else 0))
            sig = (np.sin(2 * np.pi * f * t) + 0.3 * onepole(saw(f, n), 500)) * env(n, 0.005, 0.05, 0.7, 0.04, n / SR - 0.04)
            put(sig, t0 + k * BEAT / 2, gain=0.15 if k % 2 == 0 else 0.10)
    # --- lead: simple original melody over the chords (sine with vibrato)
    if has(bar, "lead"):
        motif = [(0, 2, 2), (2, 1, 1), (3, 1, 0)] if bar % 2 == 0 else [(0, 1.5, 1), (1.5, 0.5, 2), (2, 2, 0)]
        for beat, length, idx in motif:
            m = ch[idx] + 24 - (12 if ch[idx] > 60 else 0)
            n = int(length * BEAT * SR); t = np.arange(n) / SR
            sig = np.sin(2 * np.pi * hz(m) * t + 0.25 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t * 2))
            sig *= env(n, 0.04, 0.1, 0.7, 0.15, n / SR - 0.15)
            put(sig, t0 + beat * BEAT, pan=0.1, gain=0.06)
    # --- drums
    for b in range(4):
        tb = t0 + b * BEAT
        if has(bar, "kick") and b in (0, 2):
            n = int(0.35 * SR); t = np.arange(n) / SR
            f = 110 * np.exp(-t * 28) + 45
            put(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11), tb, gain=0.36)
        if has(bar, "kick") and b == 2 and bar % 4 == 3:
            n = int(0.3 * SR); t = np.arange(n) / SR; f = 110 * np.exp(-t * 28) + 45
            put(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 10), tb + BEAT / 2, gain=0.3)
        if has(bar, "snare") and b in (1, 3):
            n = int(0.25 * SR); t = np.arange(n) / SR
            nz = rng.standard_normal(n); nz = nz - onepole(nz, 1200)
            put((nz * 0.8 + 0.4 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 18), tb, gain=0.16)
        if has(bar, "hat"):
            for h in range(2):
                n = int(0.06 * SR); t = np.arange(n) / SR
                nz = rng.standard_normal(n); nz = nz - onepole(nz, 7000)
                put(nz * np.exp(-t * 60), tb + h * BEAT / 2, pan=0.2, gain=0.06 if h else 0.035)

# master: gentle stereo delay on everything, soft clip, fades
d = int(BEAT * 0.75 * SR)
L2 = L.copy(); R2 = R.copy(); L2[d:] += 0.22 * R[:-d]; R2[d:] += 0.22 * L[:-d]
from scipy.signal import butter, sosfilt
hp = butter(2, 42, "highpass", fs=SR, output="sos")
mix = np.stack([sosfilt(hp, L2), sosfilt(hp, R2)], 1)
mix = np.tanh(mix * 1.4) / np.tanh(1.4)
fi, fo = int(2.0 * SR), int(4.0 * SR)
mix[:fi] *= np.linspace(0, 1, fi)[:, None]; mix[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5
mix *= 0.89 / np.abs(mix).max()
import os
with wave.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print(f"wrote music.wav  {DUR:.2f}s")

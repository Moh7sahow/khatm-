"""Sound design for the Khatm ad: every sound is synthesised here (no samples, no voice), so it is
royalty-free and re-runnable. Cues match scene.js (CUES + the scan formula).

Run:  python3 motion/ad/sound.py   -> motion/ad/out/khatm-ad-sound.wav (48 kHz, stereo, 20 s)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

HERE = Path(__file__).resolve().parent
SR = 48000
DUR = 20.0
N = int(SR * DUR)
rng = np.random.default_rng(1234)

CUES = dict(scanStart=8.6, scanDur=1.5, morph=11.6, shutter=14.7, lock=16.15, stamp=17.25)

L = np.zeros(N)
R = np.zeros(N)


# ------------------------------------------------------------------ helpers
def t_axis(d):
    return np.arange(int(d * SR)) / SR


def noise(d):
    return rng.standard_normal(int(d * SR))


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, "highpass", fs=SR, output="sos"), x)


def env(n, a, r, shape=2.0):
    """attack/release envelope over n samples (a, r in seconds)."""
    e = np.ones(n)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na) ** shape
    e[-nr:] *= np.linspace(1, 0, nr) ** shape
    return e


def place(sig, at, gain=1.0, pan=0.0):
    """add a mono signal (pan -1..1) or a stereo (2, n) one at time `at`."""
    i = int(at * SR)
    if sig.ndim == 1:
        l, r = sig * np.sqrt((1 - pan) / 2), sig * np.sqrt((1 + pan) / 2)
    else:
        l, r = sig
    n = min(len(l), N - i)
    if n <= 0:
        return
    L[i:i + n] += l[:n] * gain
    R[i:i + n] += r[:n] * gain


def svf_sweep(x, f0, f1, q=1.2, curve=1.0):
    """state-variable band-pass whose centre glides f0 -> f1 (log)."""
    n = len(x)
    u = np.linspace(0, 1, n) ** curve
    f = f0 * (f1 / f0) ** u
    g = np.tan(np.pi * np.clip(f, 20, SR * 0.45) / SR)
    k = 1 / q
    ic1 = ic2 = 0.0
    out = np.empty(n)
    for i in range(n):
        gi = g[i]
        a1 = 1 / (1 + gi * (gi + k))
        v3 = x[i] - ic2
        v1 = a1 * ic1 + gi * a1 * v3
        v2 = ic2 + gi * v1
        ic1 = 2 * v1 - ic1
        ic2 = 2 * v2 - ic2
        out[i] = v1
    return out


def make_ir(d=2.6, damp=4500, seed=0):
    r = np.random.default_rng(seed)
    t = t_axis(d)
    decay = np.exp(-t * 6.9 / d)
    ir = np.stack([lp(r.standard_normal(len(t)), damp) * decay, lp(r.standard_normal(len(t)), damp) * decay])
    ir[:, : int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
    return ir / np.abs(ir).sum(axis=1, keepdims=True) * 18


IR_HALL = make_ir(3.2, 5200, 1)
IR_ROOM = make_ir(1.1, 7000, 2)


def verb(sig, ir=IR_HALL, wet=0.35):
    """mono -> stereo with reverb tail."""
    dry = np.stack([sig, sig]) * np.sqrt(0.5)
    tail = np.stack([fftconvolve(sig, ir[0]), fftconvolve(sig, ir[1])])
    out = np.zeros((2, tail.shape[1]))
    out[:, : dry.shape[1]] += dry * (1 - wet)
    out += tail * wet
    return out


def sine_sweep(d, f0, f1, curve=1.0):
    t = t_axis(d)
    f = f0 * (f1 / f0) ** ((t / d) ** curve)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


# ------------------------------------------------------------------ 1. bed: drone + pad, follows the story
t = np.arange(N) / SR
auto = np.interp(t, [0, 1.5, 4, 7.5, 8.0, 8.05, 11.5, 13.5, 16.8, 17.25, 17.3, 19.5, 20],
                    [0, .55, .6, .9, 1.0, .35, .55, .75, .95, 1.0, .5, .55, .35])
lfo = 1 + 0.15 * np.sin(2 * np.pi * 0.11 * t)
sub = (np.sin(2 * np.pi * 36.7 * t) * 0.55 + np.sin(2 * np.pi * 55.0 * t + 1.3) * 0.3 + np.sin(2 * np.pi * 73.4 * t) * 0.18) * lfo
air = lp(hp(rng.standard_normal(N), 300), 2400) * 0.05 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * t))
bed = (sub * 0.33 + air) * auto
place(np.stack([bed, np.roll(bed, 211)]), 0)


def pad(freqs, at, d, gain, a=1.2, r=1.5, bright=1800):
    tt = t_axis(d)
    sig = np.zeros((2, len(tt)))
    for k, f in enumerate(freqs):
        for det, ch in ((-0.18, 0), (0.21, 1)):
            ph = rng.uniform(0, 6.28)
            w = 2 * np.pi * (f + det) * tt + ph
            sig[ch] += (np.sin(w) + 0.3 * np.sin(2 * w) + 0.12 * np.sin(3 * w)) / (1 + k * 0.4)
    sig = np.stack([lp(s, bright) for s in sig]) * env(len(tt), a, r, 1.5)
    place(sig, at, gain)


# minor colour for the problem, opens to major at the logo
pad([73.42, 110.0, 146.83, 174.61], 0.3, 7.9, 0.035, a=2.5, r=1.2, bright=1200)          # D minor
pad([73.42, 110.0, 146.83, 174.61, 220.0], 8.05, 9.3, 0.03, a=1.8, r=1.0, bright=1600)
pad([73.42, 110.0, 146.83, 185.0, 220.0, 293.66], 17.25, 2.75, 0.05, a=0.08, r=1.6, bright=2600)  # D major

# ------------------------------------------------------------------ 2. scene 1: silk thread + light on metal
def silk(d, lo=2200, hi=7500, grains=90, seed=0):
    r = np.random.default_rng(seed)
    x = bp(noise(d), lo, hi)
    g = np.zeros(len(x))
    for _ in range(int(grains * d)):
        c = r.integers(0, len(x))
        w = int(r.uniform(0.004, 0.03) * SR)
        g[c:c + w] += np.hanning(min(w, len(x) - c)) * r.uniform(0.3, 1)
    return x * (0.25 + g) * env(len(x), d * 0.3, d * 0.5, 1.5)


for at, d, pan, sd in [(0.35, 1.4, 0.4, 1), (1.6, 1.2, -0.3, 2), (2.6, 1.5, 0.15, 3)]:
    place(verb(silk(d, seed=sd) * 0.10, IR_ROOM, 0.3), at, 1.0)


def shimmer(d, base, seed=0, decay=2.0):
    r = np.random.default_rng(seed)
    tt = t_axis(d)
    s = np.zeros(len(tt))
    for ratio in (1.0, 1.59, 2.31, 3.17, 4.03):
        f = base * ratio * r.uniform(0.995, 1.005)
        s += np.sin(2 * np.pi * f * tt + r.uniform(0, 6)) * np.exp(-tt * decay * ratio ** 0.5) / ratio
    return s


# light crossing the zari (right -> left, pan follows)
for k, (at, pan) in enumerate([(0.9, 0.6), (1.7, 0.25), (2.5, -0.1), (3.2, -0.45)]):
    place(verb(shimmer(2.0, 2100 + k * 170, k, 2.5) * 0.028, IR_HALL, 0.55), at, 1.0)

# ------------------------------------------------------------------ 3. scene 2: the card
def whoosh(d, f0, f1, gain=1.0, q=1.6, curve=1.0, a=0.5, r=0.5):
    x = svf_sweep(noise(d), f0, f1, q, curve)
    return x * env(len(x), d * a, d * r, 2) * gain


place(verb(whoosh(0.9, 3500, 400, 0.22), IR_ROOM, 0.25), 3.75)               # card swings in
flutter = bp(noise(0.7), 900, 4000) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 23 * t_axis(0.7)))) * env(int(0.7 * SR), 0.05, 0.5)
place(flutter * 0.05, 4.6, pan=0.2)
# the thread snaps
snap = hp(noise(0.03), 2500) * env(int(0.03 * SR), 0.001, 0.025) * 0.6
tw = t_axis(0.45)
twang = np.sin(2 * np.pi * np.cumsum(1250 * np.exp(-tw * 1.5)) / SR) * np.exp(-tw * 9) * 0.12
place(verb(np.concatenate([snap, np.zeros(len(twang) - len(snap))]) + twang, IR_ROOM, 0.3), 5.53, 1.0, 0)
# whip pan: big stereo whoosh, moving right -> left
w = whoosh(1.0, 300, 3800, 0.55, 1.1, 0.8, 0.55, 0.45)
pan_curve = np.linspace(0.8, -0.8, len(w))
place(np.stack([w * np.sqrt((1 - pan_curve) / 2), w * np.sqrt((1 + pan_curve) / 2)]), 5.45)
# landing
tl = t_axis(0.5)
thud = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-tl * 6) + 45) / SR) * np.exp(-tl * 10) * 0.35
place(verb(thud + hp(noise(0.5), 3000) * np.exp(-tl * 60) * 0.08, IR_ROOM, 0.2), 6.42)
# tension: slow heartbeat + riser into the cut
for at in (6.85, 7.35, 7.72):
    th = t_axis(0.4)
    hb = np.sin(2 * np.pi * 48 * th) * np.exp(-th * 11) * 0.45
    place(hb, at)
rd = 1.05
riser = (sine_sweep(rd, 160, 1300, 2.2) * 0.07 + svf_sweep(noise(rd), 500, 9000, 2.0, 2.0) * 0.20) * np.linspace(0, 1, int(rd * SR)) ** 2.6
place(np.stack([riser, riser]), 8.0 - rd)

# ------------------------------------------------------------------ 4. impacts
def impact(f0=58, f1=30, d=2.6, gain=1.0, crack=0.35):
    tt = t_axis(d)
    f = f1 + (f0 - f1) * np.exp(-tt * 3.5)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.6)
    body = np.tanh(body * 1.8) * 0.8
    cr = lp(noise(d), 3500) * np.exp(-tt * 28) * crack
    return (body + cr) * gain


place(verb(impact(62, 31, 2.8, 0.85), IR_HALL, 0.3), 8.0)
place(verb(impact(70, 40, 1.0, 0.25, 0.15), IR_HALL, 0.4), 13.98)

# ------------------------------------------------------------------ 5. scene 3: the scan reads the stitches
pts = json.loads((HERE.parent / "assets" / "stitches.json").read_text())["points"]
xs = [p[0] for p in pts]
minx, maxx = min(xs), max(xs)
s0, sd = CUES["scanStart"], CUES["scanDur"]
# scanner: a moving, breathing tone
d = sd + 0.25
tt = t_axis(d)
scan = (np.sin(2 * np.pi * 220 * tt) * 0.5 + np.sin(2 * np.pi * 330.5 * tt) * 0.3) * (0.6 + 0.4 * np.sin(2 * np.pi * 14 * tt))
scan = lp(scan + bp(noise(d), 3000, 9000) * 0.25, 5000) * env(len(tt), 0.15, 0.3) * 0.06
pc = np.linspace(0.85, -0.85, len(scan))
place(np.stack([scan * np.sqrt((1 - pc) / 2), scan * np.sqrt((1 + pc) / 2)]), s0)
# one tick per real keypoint, at the moment the light reaches it
for k, (x, y) in enumerate(pts):
    ti = s0 + (maxx + 80 - x) / (maxx - minx + 160) * sd
    f = 1900 + (1 - (y - 540) / 540) * 1400
    tb = t_axis(0.09)
    tick = np.sin(2 * np.pi * f * tb) * np.exp(-tb * 70) * 0.05
    place(verb(tick, IR_ROOM, 0.35), ti, 1.0, pan=float(np.clip((x - 1085) / 600, -0.9, 0.9)))
# edges connecting: faint glassy data
d = 1.4
dt = bp(noise(d), 5000, 12000) * (np.random.default_rng(9).random(int(d * SR)) > 0.9985) * 0.9
place(verb(lp(dt, 11000), IR_HALL, 0.5) * 0.25, 10.2)

# ------------------------------------------------------------------ 6. the seal forms
m0 = CUES["morph"]
place(verb(whoosh(1.5, 250, 2500, 0.32, 1.3, 1.4, 0.4, 0.6), IR_HALL, 0.35), m0 - 0.05)
rs = sine_sweep(1.8, 110, 440, 1.0)
rs = (rs + 0.5 * sine_sweep(1.8, 165, 660, 1.0)) * env(int(1.8 * SR), 1.2, 0.5) * 0.06
place(verb(rs, IR_HALL, 0.4), m0 + 0.2)
# bezel ticks as the rings close (a watch being set)
for k in range(28):
    at = m0 + 1.0 + k * 0.042
    tb = t_axis(0.03)
    c = lp(hp(noise(0.03), 3000), 9000) * np.exp(-tb * 260) * 0.07 * (1 - k / 40)
    place(c, at, pan=0.3 * np.sin(k))
# a soft bell when the seal is whole
place(verb(shimmer(3.0, 587.3, 4, 1.2) * 0.05, IR_HALL, 0.6), m0 + 2.0)

# ------------------------------------------------------------------ 7. verification
place(verb(whoosh(0.7, 2500, 600, 0.16), IR_ROOM, 0.3), 13.95)
sh = CUES["shutter"]
for k, at in enumerate((sh, sh + 0.06)):
    tb = t_axis(0.05)
    c = bp(noise(0.05), 1500 + k * 1500, 9000) * np.exp(-tb * 140) * 0.3
    place(c, at, pan=-0.35)
# the stitches find each other: an ascending run of soft plucks
order = sorted(range(len(pts)), key=lambda i: pts[i][1])
scale = [587.33, 659.25, 739.99, 880.0, 987.77, 1174.66, 1318.51]
for k, i in enumerate(order):
    at = 15.0 + k / len(order) * 0.85 + 0.2
    if k % 2:
        continue
    f = scale[(k // 2) % len(scale)] * (1 if k < 35 else 2)
    tb = t_axis(0.35)
    pl = (np.sin(2 * np.pi * f * tb) + 0.3 * np.sin(4 * np.pi * f * tb)) * np.exp(-tb * 18) * 0.018
    place(verb(pl, IR_HALL, 0.45), at, pan=float(np.sin(k)) * 0.5)
# lock: mechanical clunk + chime
lk = CUES["lock"]
place(verb(impact(95, 55, 0.5, 0.35, 0.5), IR_ROOM, 0.25), lk)
ch = (shimmer(2.5, 587.33, 7, 1.4) + shimmer(2.5, 880.0, 8, 1.6)) * 0.05
place(verb(ch, IR_HALL, 0.5), lk + 0.02)

# ------------------------------------------------------------------ 8. the logo
st = CUES["stamp"]
rd = 0.85
rev = lp(hp(noise(rd), 2500), 12000) * np.linspace(0, 1, int(rd * SR)) ** 3 * 0.2       # reverse-cymbal swell
rup = sine_sweep(rd, 220, 880, 1.5) * np.linspace(0, 1, int(rd * SR)) ** 2 * 0.06
place(np.stack([rev + rup, np.roll(rev, 97) + rup]), st - rd)
place(verb(impact(70, 27, 3.0, 1.0, 0.5), IR_HALL, 0.3), st)                   # sub drop
bell = np.zeros(int(3.0 * SR))
tb = t_axis(3.0)
for ratio, amp in ((1.0, 1.0), (2.76, 0.5), (5.40, 0.25), (8.93, 0.12)):
    bell += np.sin(2 * np.pi * 146.83 * ratio * tb) * np.exp(-tb * (0.9 + ratio * 0.35)) * amp
place(verb(bell * 0.07, IR_HALL, 0.55), st)
# thread runs to the needle: a silk zip, right -> left in the stereo field
zd = 0.75
z = svf_sweep(noise(zd), 1500, 7000, 2.5, 1.0) * env(int(zd * SR), 0.2, 0.25) * 0.14
pz = np.linspace(-0.6, 0.6, len(z))
place(np.stack([z * np.sqrt((1 - pz) / 2), z * np.sqrt((1 + pz) / 2)]), 18.45)
# needle glint
gl = shimmer(2.2, 3520.0, 11, 2.2) * 0.035
place(verb(gl, IR_HALL, 0.6), 19.3, 1.0)

# ------------------------------------------------------------------ master
mix = np.stack([L, R])
mix = np.stack([hp(c, 24, 2) for c in mix])
fade = np.ones(N)
fade[-int(0.35 * SR):] = np.linspace(1, 0, int(0.35 * SR)) ** 1.5
mix *= fade
peak = np.abs(mix).max()
mix = np.tanh(mix / peak * 1.25) / np.tanh(1.25) * 0.89
out = HERE / "out"
out.mkdir(exist_ok=True)
import wave

pcm = (mix.T * 32767).astype("<i2")
with wave.open(str(out / "khatm-ad-sound.wav"), "wb") as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(SR)
    f.writeframes(pcm.tobytes())
print("wrote", out / "khatm-ad-sound.wav", "peak before limiter", round(float(peak), 3))

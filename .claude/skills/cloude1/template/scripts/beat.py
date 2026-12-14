# python3 -I scripts/beat.py -> a/beat.wav : своя фоновая музыка-бит под тайминг интро (115 BPM, пауза-«вдох» перед глазом, удар на 3.9 с)
import numpy as np, wave
SR = 44100; DUR = 11.4; BEAT = 0.522
rng = np.random.default_rng(3)
n = int(SR * DUR); out = np.zeros(n)
t = lambda d: np.arange(int(SR * d)) / SR

def add(x, at, v=1.0):
    i = int(at * SR); j = min(n, i + len(x)); out[i:j] += x[:j - i] * v

x = t(.45); kick = np.sin(2 * np.pi * np.cumsum(55 + 110 * np.exp(-x * 30)) / SR) * np.exp(-x * 7)
x = t(.08); hat = rng.standard_normal(len(x)) * np.exp(-x * 60); hat = np.diff(hat, prepend=0)
x = t(.25); snap = rng.standard_normal(len(x)) * np.exp(-x * 25) * .7 + np.sin(2 * np.pi * 190 * x) * np.exp(-x * 30)
x = t(1.6); f = 90 * np.exp(-x * 5) + 36
boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 2.2) + rng.standard_normal(len(x)) * np.exp(-x * 30) * .5

def pad(a, b, notes, v):  # мягкий аккорд
    x = t(b - a); s = sum(np.sin(2 * np.pi * f * x) + .3 * np.sin(4 * np.pi * f * x) for f in notes)
    e = np.minimum(1, x / .15) * np.minimum(1, (b - a - x) / .25)
    add(s * e, a, v)

GAP = (3.25, 3.88)  # тишина перед глазом
k = 0; tt = 0.35
while tt < 10.6:
    if not (GAP[0] - .05 < tt < GAP[1]):
        add(kick, tt, .9)
        if k % 2: add(snap, tt, .35)
        add(hat, tt + BEAT / 2, .25)
    tt += BEAT; k += 1
add(boom, 3.9, 1.1)
pad(0, 3.25, [220, 277.2, 329.6], .05)
pad(3.9, 7.6, [196, 246.9, 293.7], .05)
pad(7.6, 11.2, [174.6, 220, 261.6, 329.6], .05)
out *= np.minimum(1, (DUR - np.arange(n) / SR) / .6).clip(0, 1)
out = out / np.abs(out).max() * .9
st = np.stack([out, out], 1)
with wave.open('a/beat.wav', 'w') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
print('ok: a/beat.wav')

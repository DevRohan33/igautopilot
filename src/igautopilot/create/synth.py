# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""Tiny sound kit for reel soundtracks: write beat.wav next to a design and `render` mixes it in (no packages)."""
import math, random, struct, wave

SR = 44100


class Track:
    def __init__(self, dur, seed=7):
        self.dur = dur
        self.buf = [0.0] * int(SR * dur)
        self.rng = random.Random(seed)

    def add(self, t0, samples, gain=1.0):
        i0, n = int(t0 * SR), len(self.buf)
        for i, v in enumerate(samples):
            j = i0 + i
            if 0 <= j < n:
                self.buf[j] += v * gain

    def write(self, path, fade=.6):
        peak = max(abs(v) for v in self.buf) or 1
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            frames = bytearray()
            for i, v in enumerate(self.buf):
                g = min(1, (self.dur - i / SR) / fade)
                frames += struct.pack("<h", int(math.tanh(v / peak * 1.6) * .89 * g * 32767))
            w.writeframes(bytes(frames))
        print("wrote", path)

    # ---- sounds ----
    def noise(self, length, decay, hp=True):
        out, prev = [], 0.0
        for i in range(int(SR * length)):
            n = self.rng.random() * 2 - 1
            out.append((n - prev if hp else n) * math.exp(-i / SR * decay))
            prev = n
        return out

    def whoosh(self, length=.45):
        out, y = [], 0.0
        L = int(SR * length)
        for i in range(L):
            k = i / L
            y += (.02 + .5 * math.sin(math.pi * k)) * ((self.rng.random() * 2 - 1) - y)
            out.append(y * math.sin(math.pi * k) ** 1.5)
        return out

    def riser(self, length):
        out, y, ph = [], 0.0, 0.0
        L = int(SR * length)
        for i in range(L):
            k = i / L
            y += (.01 + .4 * k * k) * ((self.rng.random() * 2 - 1) - y)
            ph += 2 * math.pi * (200 + 1400 * k * k) / SR
            out.append((y * .8 + math.sin(ph) * .15) * k * k)
        return out

    def clap(self):
        out = [0.0] * int(SR * .3)
        for k, off in enumerate((0, .011, .022)):
            for i, v in enumerate(self.noise(.25 if k == 2 else .02, 18 if k == 2 else 120, hp=False)):
                j = int(off * SR) + i
                if j < len(out):
                    out[j] += v * (.6 if k < 2 else 1)
        a = b = 0.0
        res = []
        for v in out:
            a += .45 * (v - a)
            b += .06 * (a - b)
            res.append(a - b)
        return res

    def impact(self, boom=2.6):
        s = kick(boom, 1.4)
        n = self.noise(.9, 5, hp=False)
        y, out = 0.0, []
        for i in range(len(s)):
            y += .08 * ((n[i] if i < len(n) else 0) - y)
            out.append(s[i] * 1.1 + y * .9)
        return out

    def click(self):
        return self.noise(.03, 160)

    def groove(self, t0, t1, prog, bpm=120, claps=True, hats=True, gain=1.0):
        """Kick on every beat, clap on 2 and 4, hats, bass and chord stabs; prog = [(root, [chord])] per 2-beat bar."""
        beat = 60 / bpm
        step = beat / 4
        K, CL = kick(), self.clap()
        for s in range(int(t0 / step), int(t1 / step)):
            t = s * step
            beat_i, sub = divmod(s, 4)
            if sub == 0:
                self.add(t, K, .95 * gain)
                if claps and beat_i % 2 == 1:
                    self.add(t, CL, .5 * gain)
            if hats:
                self.add(t, self.noise(.05 if sub == 2 else .025, 90), (.2 if sub == 2 else .08) * gain)
            root, chord = prog[int(t / (beat * 4)) % len(prog)]
            if sub in (2, 3) or (sub == 1 and beat_i % 2):
                self.add(t, tone(root * (2 if sub == 3 else 1), .2, "saw", 9, .004, .12), .5 * gain)
            if s % 8 == 0:
                for f in chord:
                    self.add(t, tone(f, 1.6, "tri", 2.2, .01, .3), .06 * gain)


def tone(freq, length, wave_="sin", decay=3.0, attack=.005, lp=1.0):
    out, ph, y = [], 0.0, 0.0
    for i in range(int(SR * length)):
        t = i / SR
        ph = (ph + freq / SR) % 1
        v = (2 * ph - 1) if wave_ == "saw" else (4 * abs(ph - .5) - 1) if wave_ == "tri" else math.sin(2 * math.pi * ph)
        y += lp * (v - y)
        out.append(y * min(1, t / attack) * math.exp(-t * decay))
    return out


def kick(boom=1.0, length=.45):
    out, ph = [], 0.0
    for i in range(int(SR * length)):
        t = i / SR
        ph += 2 * math.pi * (45 + 110 * math.exp(-t * 28)) / SR
        out.append(math.sin(ph) * math.exp(-t * (7 / boom)))
    return out


def ding(f=1318.5):
    return [a + b for a, b in zip(tone(f, 1.2, decay=3.5, attack=.002), tone(f * 1.5, 1.2, decay=5, attack=.002))]


def chime(base=880):
    out = [0.0] * int(SR * 1.4)
    for k, f in enumerate((base, base * 1.25, base * 1.5)):
        for i, v in enumerate(tone(f, 1.2, decay=3.2, attack=.002)):
            j = int(k * .07 * SR) + i
            if j < len(out):
                out[j] += v * .5
    return out


def buzzer():
    # "wrong answer": two falling saw notes
    return tone(220, .22, "saw", 2, .005, .25) + tone(165, .4, "saw", 3, .005, .25)


def pop(f=900):
    out, ph = [], 0.0
    for i in range(int(SR * .12)):
        t = i / SR
        ph += 2 * math.pi * f * (1 + 2 * math.exp(-t * 60)) / SR
        out.append(math.sin(ph) * math.exp(-t * 40))
    return out

"""A flower made of nothing but letters. Run render.py to film it.

The functions between the two rulers are the ones you see on screen. The film
shows this file, runs these lines for every frame, and prints their real values.
"""
import numpy as np
from types import SimpleNamespace as Part
from letters import WORDS, build

FPS, SECONDS = 30, 20.6
DT = 1 / FPS
FLOOR = -1.45
EM = 0.047                                   # height of a letter; the bloom is about 2 wide
PETALS, FALL = 32, 6                         # petals in the bloom, and how many let go
GRAVITY = np.array([0, -3.4, 0])
PHRASES, TILES = build()
rng = np.random.default_rng(27)


def lerp(a, b, t):
    if np.ndim(a) > np.ndim(t) > 0:
        t = t[..., None]
    return a + (b - a) * t


def smooth(a, b, t):
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bend(y):
    return 0.10 * np.sin(y * 1.25), 0.05 * np.sin(y * 1.9)


# ------------------------------------------------------------------ on screen

def grow_stem(t):
    """The stem climbs out of the floor."""
    top = lerp(FLOOR, 0.36, smooth(0.4, 3.0, t))
    land = smooth(0.0, 0.30, top - STEM.y)
    x, z = bend(STEM.y)
    return tube(STEM, x, z), land


def unroll_leaves(t):
    """Each leaf starts as a curl, then lets go."""
    land = smooth(0.0, 0.7, t - LEAF.due)
    loose = smooth(0.3, 1.9, t - LEAF.due)
    curl = lerp(LEAF.tight, LEAF.open, loose)
    return sheet(LEAF, curl), land


def weave_bud(t):
    """Words wrap the bud, from the base up."""
    due = lerp(4.0, 6.3, BLOOM.row) + BLOOM.luck
    land = smooth(0.0, 0.9, t - due)
    return sheet(BLOOM, BLOOM.bud), land


def open_bloom(t):
    """Outer petals first. The heart goes last."""
    turn = smooth(7.7, 11.2, t) * 1.65
    open = smooth(0, 1, turn - .65 * BLOOM.heart)
    curl = lerp(BLOOM.bud, BLOOM.open, open)
    return sheet(BLOOM, curl), 1.0


def turn_letters(t):
    """A ripple crosses the petals. Letters flip over."""
    late = BLOOM.row + BLOOM.luck
    reach = (t - 9.4) / 0.8 - late
    flip = 2 * np.pi * smooth(0, 0.8, reach)
    lean = BLOOM.lean + 0.3 * np.sin(flip)
    return flip, lean


def let_go(t):
    """A petal falls slow when flat, fast on edge."""
    for p in falling(t):
        face = p.speed @ p.normal
        air = 5 * face * p.normal + p.speed / 2
        p.speed += DT * (GRAVITY - air)
        p.place += DT * p.speed
        settle(p)
    return carry(BLOOM, BLOOM.open), 1.0


def blow(t):
    """Air rises from underneath and takes them up."""
    rise = smooth(15.3, 16.0, t)
    gust = rise - smooth(17.4, 19.2, t)
    for p in falling(t):
        wind = gust * draught(p.place)
        fly(p, wind)
    lift = gust * flutter(t) * (1 - BLOOM.heart)
    curl = lerp(BLOOM.open, BLOOM.bud, lift)
    return carry(BLOOM, curl), 1.0

# ------------------------------------------------------------------ backstage


CUES = [(0.0, grow_stem), (2.9, unroll_leaves), (4.1, weave_bud), (7.6, open_bloom), (9.4, turn_letters), (11.3, let_go), (15.1, blow)]


def profile(kind, v):
    v = np.clip(v, 1e-4, 1)
    return np.sin(np.pi * v ** 0.75) if kind == "leaf" else 0.12 + 0.88 * np.sin(v * np.pi / 2) ** 0.85


def rim(kind, u):
    return 1 - (0.30 * np.abs(u) ** 2.5 if kind == "petal" else 0)


def surface(s, curl, u, row):
    """A petal: a bent spine, wrapped sideways around a cup, with a ruffle."""
    a, b, c, cup = np.moveaxis(curl, -1, 0)
    v = row * rim(s.kind, u)
    r, y, dv = s.r0 + 0 * v, 0 * v, v / 7
    for i in range(7):
        q = (i + 0.5) * dv
        th = a + b * q + c * q ** 3
        r, y = r + np.sin(th) * dv * s.L, y + np.cos(th) * dv * s.L
    th = a + b * v + c * v ** 3
    k = u * s.W * profile(s.kind, v) / cup
    d = cup * (1 - np.cos(k)) + s.ruffle * v * v * (np.sin(u * 5 + s.phase) + .5 * np.sin(u * 9 + s.phase * 2.3 + v * 4))
    r, y, lat = r - np.cos(th) * d, y + np.sin(th) * d, cup * np.sin(k)
    cs, sn = np.cos(s.phi), np.sin(s.phi)
    return np.stack([r * cs - lat * sn, y, r * sn + lat * cs], -1) + s.base


def frame(f, u, w):
    """Position, reading direction, upward direction and normal at (u, w)."""
    e = 2e-3
    p, pu, pw = f(u, w), f(u + e, w), f(u, w + e)
    unit = lambda x: x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-9)
    along, up = unit(pu - p), unit(pw - p)
    return p, along, up, unit(np.cross(along, up))


EYE = np.array([0., 0, 5])                   # set by the camera before each frame


def sheet(s, curl):
    """Lay the letters on their petals. Seen from behind, words are set the other way so they still read."""
    f = lambda u, w: surface(s, curl, u, w)
    p, along, up, n = frame(f, s.mid, s.row)
    behind = np.sum(n * (EYE - carry_points(s, p)), -1) * s.side < 0
    return frame(f, np.where(behind, 2 * s.mid - s.u, s.u), s.row)


def tube(s, x, z):
    ring = np.stack([np.cos(s.a), 0 * s.a, np.sin(s.a)], -1)
    p = np.stack([x, s.y, z], -1) + ring * s.R
    up = np.stack([-ring[:, 2], 0 * s.a, ring[:, 0]], -1)
    along = np.broadcast_to([0., 1, 0], p.shape)
    return p, along, up, ring


# --- where every letter lives

def runs(length, em):
    """Fill one line with whole phrases, spaced to reach both ends. Yields (tile, centre, phrase centre)."""
    size = lambda p: sum(a for _, a in p) * em
    line, left = [], length
    while fits := [p for p in PHRASES if size(p) <= left]:
        line.append(fits[rng.integers(len(fits))])
        left -= size(line[-1]) + 0.40 * em
    if not line:                             # too narrow for a phrase: as many letters of one as will go
        one = PHRASES[rng.integers(9)]
        while one and size(one) > length:
            one = one[:-1]
        line, left = [one], length - size(one)
    left = max(left + 0.40 * em, 0) if len(line) > 1 else left
    gap = 0.40 * em + left / max(len(line) - 1, 1)
    x = left / 2 if len(line) == 1 else 0
    for p in line:
        at = x
        for tile, a in p:
            if tile >= 0:
                yield tile, at + a * em / 2, x + size(p) / 2
            at += a * em
        x = at + gap


def weave(kind, specs):
    cols = {k: [] for k in "tile u mid row who".split()}
    for who, s in enumerate(specs):
        lines = int(s["L"] / (EM * 0.98))
        for j in range(lines):
            row = (j + 0.75) / lines
            half = s["W"] * profile(kind, row * 0.93) * 0.98
            for tile, x, mid in runs(2 * half, EM):
                for k, val in zip(cols, (tile, x / half - 1, mid / half - 1, row, who)):
                    cols[k].append(val)
    part = Part(kind=kind, **{k: np.array(v) for k, v in cols.items()})
    for k in specs[0]:
        setattr(part, k, np.array([s[k] for s in specs], float)[part.who])
    part.specs, part.n, part.side = specs, len(part.tile), 1
    part.luck = rng.random(part.n) * 0.7
    return part


def petals():
    out = []
    for i in range(PETALS):
        t, j = i / (PETALS - 1), lambda: rng.random() * 2 - 1
        a, e = lerp(.20, .84, t), lerp(-.10, -.40, t)
        ao, eo = lerp(.14, 1.28, t) + .06 * j(), lerp(-.70, 2.0, t ** .95) + .12 * j()
        out.append(dict(phi=i * 2.39996 + .15 * j(), L=lerp(.52, 1.10, t ** .8), W=lerp(.24, .72, t ** .7),
                        r0=lerp(.02, .09, t), heart=1 - t, bud=[a, e - a, 0, lerp(.15, .42, t)],
                        open=[ao, eo - ao, .2 * rng.random(), lerp(.20, .68, t)], ruffle=lerp(.012, .045, t),
                        phase=rng.random() * 9, base=[0, lerp(.16, 0, t), 0], tint=rng.random()))
    return out


def leaves():
    out = []
    for y, phi, L, W, due in ((-.42, .5, .62, .15, 2.9), (-.74, 3.4, .74, .18, 3.05), (-1.04, 5.5, .82, .19, 3.2)):
        x, z = bend(y)
        out.append(dict(phi=phi, L=L, W=W, r0=.04, tight=[.1, 2.6, 2.0, .10], open=[.70, .85, .3, .30], ruffle=.02,
                        phase=phi * 3, base=[x, y, z], due=due, tint=.6))
    for i in range(5):
        out.append(dict(phi=i * 1.2566 + .3, L=.40, W=.10, r0=.05, tight=[.9, -1.0, 0, .3], open=[1.45, .8, 0, .3],
                        ruffle=.01, phase=i, base=[0, -.02, 0], due=3.5, tint=.4))
    return out


def stalk():
    R, tile, a, y = .052, [], [], []
    for c in range(7):
        for t, x, _ in runs(-FLOOR + .02, EM):
            tile.append(t), a.append(c * 2 * np.pi / 7), y.append(FLOOR + x)
    n = len(tile)
    return Part(kind="stem", tile=np.array(tile), a=np.array(a), y=np.array(y), R=R, n=n, luck=rng.random(n), tint=np.full(n, .4))


def crooked(n):
    """Hand-set type: nearly all sit a little off, some lean, a few are sideways or upside down."""
    lean, kind = rng.normal(0, .11, n), rng.random(n)
    some, few = kind > .84, kind > .95
    lean[some] = rng.choice([-1, 1], some.sum()) * rng.uniform(.4, 1.0, some.sum())
    lean[few] = rng.choice([np.pi / 2, -np.pi / 2, np.pi], few.sum())
    return lean


STEM, LEAF, BLOOM = stalk(), weave("leaf", leaves()), weave("petal", petals())


for part in (STEM, LEAF, BLOOM):
    part.lean = crooked(part.n) * (1 if part is BLOOM else .8)


# --- petals that have let go

class Fallen:
    def __init__(self, who, when):
        s = BLOOM.specs[who]
        self.who, self.when, self.place, self.turn = who, when, None, np.eye(3)
        one = Part(kind="petal", **{k: np.array(v, float) for k, v in s.items()})
        curl = np.array(s["open"], float)
        u, w = np.meshgrid(np.linspace(-1, 1, 7), np.linspace(.1, 1, 7))
        self.home = surface(one, curl, np.array(0.), np.array(.55))
        self.body = surface(one, curl, u.ravel(), w.ravel()) - self.home
        self.flat = frame(lambda a, b: surface(one, curl, a, b), np.array(0.), np.array(.55))[3]
        out = self.home * [1, 0, 1] / np.linalg.norm(self.home[[0, 2]])
        self.place, self.speed = self.home.copy(), out * .22 + np.array([0, .25, 0])
        self.whirl = np.cross([0, 1, 0], out) * 1.1 + np.random.default_rng(who).normal(size=3) * .5

    @property
    def normal(self):
        return self.turn @ self.flat


def reset():
    global FALLEN
    r = np.random.default_rng(4)
    away = [i for i in range(PETALS - 1, 0, -1) if np.cos(BLOOM.specs[i]["phi"] - .37) < .55]     # not at the camera
    who = away[:2 * FALL:2]
    FALLEN = [Fallen(w, 11.5 + .30 * i + .1 * r.random()) for i, w in enumerate(who)]


def falling(t):
    return [p for p in FALLEN if t >= p.when]


def draught(at):
    """Drawn in along the floor, up around the stem, turning as it climbs."""
    x, y, z = at
    d = np.hypot(x, z) + 1e-4
    low = 1 - smooth(FLOOR, FLOOR + 1, y)
    up = 3.3 * np.exp(-d * d / 6) * (1 - 1.3 * smooth(-.8, .5, y))
    inward = 1.8 * low * min(1, d) + 5.0 * max(0, d - .85)
    turn = 1.9 * min(1, 1.1 / d)
    return np.array([-x / d * inward - z / d * turn, up, -z / d * inward + x / d * turn])


def fly(p, wind):
    """The same plate as in let_go, but it is the moving air it feels."""
    felt = p.speed - wind
    p.speed += DT * (GRAVITY - 5 * (felt @ p.normal) * p.normal - felt / 2)
    p.place += DT * p.speed
    p.whirl += DT * np.linalg.norm(wind) * np.sin(np.array([1.9, 1.2, 1.6]) * p.place[1] * 2 + p.who * 2) * .9
    settle(p)


def flutter(t):
    return .30 * (1 + .30 * np.sin(t * 13 + BLOOM.phase * 2))


def spin(turn, w):
    a = np.linalg.norm(w) + 1e-9
    x, y, z = w / a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return (np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K) @ turn


def settle(p):
    """Turn with the air; on the floor, lie down and stop."""
    low = (p.body @ p.turn.T)[:, 1].min() + p.place[1]
    if low < FLOOR + .02:
        p.place[1] += FLOOR + .02 - low
        p.speed *= [.86, 0 if p.speed[1] < 0 else 1, .86]
        n = p.normal
        p.whirl = p.whirl * .78 + np.cross(n, [0, np.sign(n[1]) or 1, 0]) * .75
    else:
        p.whirl = p.whirl * .985 + .05 * np.sin(np.array([2.1, 1.3, 1.7]) * p.place[1] * 3 + p.who)
    p.turn = spin(p.turn, p.whirl * DT)


def carry_points(s, p, who=None):
    if s.kind != "petal":
        return p
    p, who = p.copy(), s.who if who is None else who
    for f in FALLEN:
        if f.loose:
            m = who == f.who
            p[m] = (p[m] - f.home) @ f.turn.T + f.place
    return p


def carry(s, curl):
    """The bloom, with loose petals moved to wherever they have got to."""
    curl = curl.copy()
    for f in FALLEN:
        if f.loose:
            curl[s.who == f.who] = s.open[s.who == f.who]
    s.now = curl
    p, along, up, n = sheet(s, curl)
    for f in FALLEN:
        if f.loose:
            m = s.who == f.who
            along[m], up[m], n[m] = along[m] @ f.turn.T, up[m] @ f.turn.T, n[m] @ f.turn.T
    return tear(s, carry_points(s, p)), along, up, n


def tear(s, p):
    """In the wind, one letter in eight comes off a fallen petal and rides up by itself."""
    q = np.clip((s.clock - 15.7 - 1.5 * s.luck / .7) / 2.6, 0, 1)
    q = np.where(s.torn, q, 0)[:, None]
    a = s.spot * 2 * np.pi + 5.5 * q[:, 0]
    r = .35 + 1.0 * s.spot2 + .5 * q[:, 0] ** 2
    path = np.stack([np.cos(a) * r, FLOOR + .1 + 3.0 * q[:, 0] ** 1.2, np.sin(a) * r], -1)
    s.fade = 1 - smooth(.72, 1, q[:, 0])
    s.tumble = q[:, 0] * (6 + 10 * s.spot2)
    return lerp(p, path, smooth(0, .35, q))


def mark_loose(t):
    BLOOM.clock = t
    for f in FALLEN:
        f.loose = t >= f.when


reset()
BLOOM.spot, BLOOM.spot2, BLOOM.fade, BLOOM.tumble = rng.random(BLOOM.n), rng.random(BLOOM.n), np.ones(BLOOM.n), np.zeros(BLOOM.n)
BLOOM.torn = np.isin(BLOOM.who, [f.who for f in FALLEN]) & (rng.random(BLOOM.n) < .125)
mark_loose(0)

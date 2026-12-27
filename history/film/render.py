"""Films flower.py. Usage:  python render.py            the whole film
                            python render.py 9.5 12     single frames, as PNG"""
import ast, inspect, io, subprocess, sys, tokenize
from multiprocessing import Pool
from pathlib import Path
import cv2
import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFont
import flower as F
from flower import lerp, smooth

W, H = 1080, 1920
FOCAL, MID = 2600.0, np.array([540.0, 1085.0])
KEY = np.array([-.60, .72, .50]) / np.linalg.norm([-.60, .72, .50])      # the lamp
OUT = Path(__file__).parent


# ---------------------------------------------------------------- pixels

@njit(cache=True, fastmath=True)
def hide(depth, xy, w, tris):
    """Petals draw nothing. They only record how near they are, so letters behind them stay hidden."""
    h, wd = depth.shape
    for i in range(len(tris)):
        a, b, c = tris[i]
        if w[a] <= -1e8 or w[b] <= -1e8 or w[c] <= -1e8: continue
        x0, y0, x1, y1, x2, y2 = xy[a, 0], xy[a, 1], xy[b, 0], xy[b, 1], xy[c, 0], xy[c, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-6: continue
        for y in range(max(0, int(min(y0, y1, y2))), min(h - 1, int(max(y0, y1, y2)) + 1) + 1):
            for x in range(max(0, int(min(x0, x1, x2))), min(wd - 1, int(max(x0, x1, x2)) + 1) + 1):
                p = ((x1 - x) * (y2 - y) - (x2 - x) * (y1 - y)) / area
                q = ((x2 - x) * (y0 - y) - (x0 - x) * (y2 - y)) / area
                r = 1 - p - q
                if p >= -1e-3 and q >= -1e-3 and r >= -1e-3:
                    d = p * w[a] + q * w[b] + r * w[c]
                    if d > depth[y, x]: depth[y, x] = d


@njit(cache=True, fastmath=True)
def stamp(img, depth, xy, near, right, up, tile, colour, big, mid, small):
    """Print letters, far ones first. right/up are one letter-height on screen."""
    h, wd = depth.shape
    for i in range(len(xy)):
        ax, ay, bx, by = right[i, 0], right[i, 1], up[i, 0], up[i, 1]
        det = ax * by - bx * ay
        if abs(det) < 1: continue
        size = np.sqrt(abs(det))
        k, T = (1.0, big) if size > 42 else ((0.5, mid) if size > 19 else (0.25, small))
        th, tw = T.shape[1], T.shape[2]
        rx, ry = 1.75 * abs(ax) + .75 * abs(bx), 1.75 * abs(ay) + .75 * abs(by)
        cx, cy = xy[i]
        if cx + rx < 0 or cy + ry < 0 or cx - rx > wd or cy - ry > h: continue
        for y in range(max(0, int(cy - ry)), min(h, int(cy + ry) + 2)):
            for x in range(max(0, int(cx - rx)), min(wd, int(cx + rx) + 2)):
                dx, dy = x + .5 - cx, y + .5 - cy
                tx = (112 + 64 * (dx * by - bx * dy) / det) * k - .5
                ty = (46 - 64 * (ax * dy - dx * ay) / det) * k - .5
                if tx < 0 or ty < 0 or tx >= tw - 1 or ty >= th - 1: continue
                u, v = int(tx), int(ty)
                fu, fv = tx - u, ty - v
                g = tile[i]
                c = (T[g, v, u] * (1 - fu) + T[g, v, u + 1] * fu) * (1 - fv) + (T[g, v + 1, u] * (1 - fu) + T[g, v + 1, u + 1] * fu) * fv
                if c < .02 or near[i] < depth[y, x]: continue
                c = min(1., c * 1.2)
                for m in range(3): img[y, x, m] += (colour[i, m] - img[y, x, m]) * c


# ---------------------------------------------------------------- camera

SHOTS = np.array([  # time, yaw, pitch, distance, look-at height
    [0.0, -.70, .05, 5.6, -1.00], [2.8, -.42, .07, 5.8, -.62], [5.0, -.15, .09, 5.4, -.10], [7.4, .10, .12, 4.9, .22],
    [9.7, .45, .50, 3.5, .22], [11.3, .72, .55, 4.9, .05], [13.8, 1.00, .22, 7.2, -.38], [15.4, 1.14, .20, 7.2, -.42], [17.4, 1.42, .09, 6.9, -.28], [20.6, 1.85, .15, 7.2, -.40]])


def camera(t):
    T, P = SHOTS[:, 0], SHOTS[:, 1:]
    M = np.gradient(P, T, axis=0)
    M[0] = M[-1] = 0
    i = int(np.clip(np.searchsorted(T, t) - 1, 0, len(T) - 2))
    s = T[i + 1] - T[i]; k = np.clip((t - T[i]) / s, 0, 1)
    yaw, pitch, dist, at = ((2*k**3-3*k*k+1)*P[i] + (k**3-2*k*k+k)*s*M[i] + (3*k*k-2*k**3)*P[i+1] + (k**3-k*k)*s*M[i+1])
    at = np.array([0, at, 0])
    z = np.array([np.sin(yaw) * np.cos(pitch), np.sin(pitch), np.cos(yaw) * np.cos(pitch)])
    x = np.array([z[2], 0, -z[0]]) / np.hypot(z[0], z[2])
    return at + z * dist, np.stack([x, np.cross(z, x), z])


def project(p, eye, R):
    q = (p - eye) @ R.T
    d = np.maximum(-q[..., 2], .05)
    return np.stack([MID[0] + FOCAL * q[..., 0] / d, MID[1] - FOCAL * q[..., 1] / d], -1), d


# ---------------------------------------------------------------- the invisible sheets

def grid(nu, nv):
    i = np.arange((nu - 1) * (nv - 1)); a = i // (nu - 1) * nu + i % (nu - 1)
    return np.concatenate([np.stack([a, a + 1, a + nu], 1), np.stack([a + 1, a + nu + 1, a + nu], 1)])


def mesh(part, curls, reach):
    nu, nv = 17, 15
    u, w = (g.ravel() for g in np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0.02, 1, nv)))
    P, T, tri = [], [], grid(nu, nv)
    for who, s in enumerate(part.specs):
        if reach[who] <= 0: continue
        one = F.Part(kind=part.kind, **{k: np.array(v, float) for k, v in s.items()})
        p = F.surface(one, np.asarray(curls[who], float), u, w * reach[who])
        T.append(tri + sum(map(len, P)))
        P.append(F.carry_points(part, p, np.full(len(p), who)))
    return (np.concatenate(P), np.concatenate(T)) if P else (np.zeros((0, 3)), np.zeros((0, 3), int))


FIRST = np.array([np.argmax(F.BLOOM.who == i) for i in range(F.PETALS)])


def sheets(t):
    top = min(lerp(F.FLOOR, .36, smooth(.4, 3.0, t)), .02)
    y, a = (g.ravel() for g in np.meshgrid(np.linspace(F.FLOOR, top, 24), np.linspace(0, 2 * np.pi, 11), indexing="ij"))
    x, z = F.bend(y)
    parts = [(np.stack([x + .047 * np.cos(a), y, z + .047 * np.sin(a)], -1), grid(11, 24))]
    L = F.LEAF.specs
    loose = [smooth(.3, 1.9, t - s["due"]) for s in L]
    parts.append(mesh(F.LEAF, [lerp(np.array(s["tight"]), np.array(s["open"]), o) for s, o in zip(L, loose)], [smooth(.2, .9, t - s["due"]) for s in L]))
    B = F.BLOOM.specs
    turn = smooth(7.7, 11.2, t) * 1.65
    woven = np.clip((t - 4.75) / 2.6, 0, 1)
    if t >= F.CUES[-1][0]:
        parts.append(mesh(F.BLOOM, F.BLOOM.now[FIRST], [1] * len(B)))
    else: parts.append(mesh(F.BLOOM, [lerp(np.array(s["bud"]), np.array(s["open"]), smooth(0, 1, turn - .65 * s["heart"])) for s in B], [woven] * len(B)))
    P, T, n = [], [], 0
    for p, tri in parts:
        P.append(p); T.append(tri + n); n += len(p)
    return np.concatenate(P), np.concatenate(T).astype(np.int64)


# ---------------------------------------------------------------- light

SH, REACH = 1000, 2.1
_z = KEY; _x = np.array([_z[2], 0, -_z[0]]) / np.hypot(_z[0], _z[2]); LAMP = np.stack([_x, np.cross(_z, _x), _z])
TAPS = np.array([[np.cos(i * 2.4), np.sin(i * 2.4)] for i in range(14)]) * np.sqrt((np.arange(14) + .5) / 14)[:, None] * 13


def lampward(p):
    q = (p - [0, -.3, 0]) @ LAMP.T
    return (q[..., :2] * [1, -1] / REACH + 1) * SH / 2, q[..., 2]


def lit(p, n, depth, eye):
    """How bright each letter is: facing the lamp, shaded by other petals, or lit through from behind."""
    xy, d = lampward(p)
    s = 0
    for tap in TAPS:
        i = np.clip((xy + tap).astype(int), 0, SH - 1)
        s = s + (depth[i[:, 1], i[:, 0]] < d + .035)
    s = s / len(TAPS)
    v = eye - p; v /= np.linalg.norm(v, axis=1, keepdims=True)
    n = n * np.sign(np.sum(n * v, 1, keepdims=True) + 1e-9)
    f = n @ KEY
    return .34 + (.14 + .86 * s) * (.92 * smooth(-.25, 1, f) + .42 * smooth(0, .9, -f)), s


# ---------------------------------------------------------------- the code on screen

SRC = Path(F.__file__).read_text(encoding="utf-8").split("\n")
CODE, SMALL, TINY = (ImageFont.truetype(str(OUT / "fonts/code.ttf"), s) for s in (27, 24, 19))
TALL, LEFT, TOP, ROWS = 40, 66, 176, 10
INK = dict(plain=(214, 206, 210), key=(255, 128, 152), name=(255, 214, 205), num=(150, 226, 184), text=(128, 118, 124), op=(160, 150, 156))


def colours():
    out = [[] for _ in SRC]
    prev = ""
    for k in tokenize.generate_tokens(io.StringIO("\n".join(SRC)).readline):
        if k.type in (tokenize.NAME, tokenize.NUMBER, tokenize.OP, tokenize.STRING, tokenize.COMMENT) and k.start[0] == k.end[0]:
            kind = {tokenize.NUMBER: "num", tokenize.OP: "op", tokenize.STRING: "text", tokenize.COMMENT: "text"}.get(k.type, "plain")
            if k.string in ("def", "for", "in", "return", "if", "else"): kind = "key"
            elif prev == "def": kind = "name"
            out[k.start[0] - 1].append((k.start[1], k.string, INK[kind]))
        prev = k.string
    return out


PAINT = colours()


class Act:
    """One on-screen function: its lines, and which name each line sets."""
    def __init__(self, fn):
        self.fn, (body, self.first) = fn, inspect.getsourcelines(fn)
        self.last = self.first + len([b for b in body if b.strip()]) - 1
        tree = ast.parse("".join(body)).body[0]
        self.sets, self.steps = {}, []
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AugAssign, ast.For, ast.Return, ast.Expr)) and not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
                line = node.lineno + self.first - 1
                self.steps.append(line)
                if isinstance(node, (ast.Assign, ast.AugAssign)):
                    self.sets[line] = ast.unparse(node.targets[0] if isinstance(node, ast.Assign) else node.target).strip("()")
        self.steps.sort()

    def run(self, t):
        """Run it for real, writing down what each line produced."""
        seen, last = {}, [None]

        def note(fr):
            if last[0] in self.sets:
                try: seen[last[0]] = np.array(eval(self.sets[last[0]].split(",")[0], fr.f_globals, fr.f_locals), float)
                except Exception: pass

        def trace(fr, event, arg):
            if fr.f_code is not self.fn.__code__: return None
            if event in ("line", "return"): note(fr); last[0] = fr.f_lineno
            return trace
        sys.settrace(trace)
        try: result = self.fn(t)
        finally: sys.settrace(None)
        return result, seen


ACTS = [(t, Act(fn)) for t, fn in F.CUES]


def show(v):
    if v.ndim == 0: return f"{v:.2f}"
    if v.shape == (3,): return " ".join(f"{x + 0.0:.1f}" for x in np.round(v, 1))
    v = v[..., 0] if v.ndim > 1 else v
    return f"{v.min():.2f}…{v.max():.2f}"


def panel(t, seen, landed, total):
    im = Image.new("RGB", (W, 640)); d = ImageDraw.Draw(im)
    i = max(k for k, (s, _) in enumerate(ACTS) if t >= s)
    start, act = ACTS[i]
    prev = ACTS[i - 1][1].first if i else act.first
    scroll = lerp(prev, act.first, smooth(0, .55, t - start)) if i else act.first
    step = act.steps[int((t - start) / .27) % len(act.steps)]
    fade = smooth(.0, .5, t)
    for line in range(int(scroll) - 1, int(scroll) + ROWS + 2):
        if not 1 <= line <= len(SRC) or SRC[line - 1].startswith("# ---"): continue
        y = TOP + (line - scroll) * TALL
        edge = np.clip((y - TOP + TALL) / TALL, 0, 1) * np.clip((TOP + ROWS * TALL - y) / TALL, 0, 1) * fade
        mine = act.first <= line <= act.last
        if not mine: edge *= .5 * (1 - smooth(.1, .5, t - start)) * (line < act.first)
        if edge <= .02: continue
        on = line == step
        g = edge * (1.0 if on else .62)
        if on: d.rounded_rectangle((LEFT - 18, y - 5, W - 48, y + TALL - 7), 7, fill=tuple(int(c * edge) for c in (52, 20, 30)))
        for col, s, c in PAINT[line - 1]:
            d.text((LEFT + col * 16.2, y), s, tuple(int(k * g) for k in c), font=CODE)
        if mine and line in seen and line <= step:
            s = show(seen[line])
            tight = seen[line].shape == (3,)
            d.text((W - 66, y + (5 if tight else 2)), s, tuple(int(k * g) for k in (150, 226, 184)), font=TINY if tight else SMALL, anchor="ra")
    d.text((LEFT, 112), "flower.py", tuple(int(k * fade) for k in (128, 118, 124)), font=SMALL)
    d.text((W - 66, 112), f"{landed:,} of {total:,} letters", tuple(int(k * fade) for k in (255, 176, 190)), font=SMALL, anchor="ra")
    # letters leave from the return line of the function that made them
    spout = [(LEFT + 4 * 16.2, LEFT + max(c + len(s) for c, s, _ in PAINT[a.last - 1]) * 16.2, TOP + (a.last - scroll) * TALL + 14) for _, a in ACTS[:3]]
    return np.asarray(im), spout


# ---------------------------------------------------------------- one frame

DEEP, ROSE, PALE = np.array([.80, .08, .26]), np.array([1., .34, .48]), np.array([1., .80, .80])
WHO = [F.STEM, F.LEAF, F.BLOOM]
F.STEM.hidden, F.LEAF.hidden, F.BLOOM.hidden = 0 * F.STEM.y, 0 * F.LEAF.u, smooth(.25, .6, F.BLOOM.heart)
LUCK = [np.random.default_rng(i).random((p.n, 4)) for i, p in enumerate(WHO)]


def paint(part):
    if part.kind == "petal":
        r = part.row[:, None]
        c = lerp(lerp(DEEP, ROSE, smooth(.1, .6, r)), PALE, smooth(.5, 1.05, r) * (.6 + .4 * part.tint[:, None]))
        return c * (.88 + .2 * part.tint[:, None])
    v = (part.row if part.kind == "leaf" else (part.y - F.FLOOR) / -F.FLOOR * .5)[:, None]
    return lerp(np.array([.08, .50, .34]), np.array([.55, .95, .72]), v * .9)


PAINTS = [paint(p) for p in WHO]


def draw(t, warm=False):
    F.mark_loose(t)
    eye, R = camera(t)
    F.EYE = eye
    seen, laid = {}, []
    now = max(k for k, (s, _) in enumerate(ACTS) if t >= s)
    made = {}
    for k, (_, act) in enumerate(ACTS):
        if k == now or k < 2 or (k == 2 and now < 3) or (k == 3 and now == 4) or k == 4:
            made[k], s = act.run(t)
            if k == now: seen = s
    if warm: return
    laid = [made[0], made[1], made[now] if now >= 5 else made[3] if now >= 3 else made[2]]
    flip, lean = made[4]
    TURN = [(0 * F.STEM.lean, F.STEM.lean), (0 * F.LEAF.lean, F.LEAF.lean), (flip, lean)]

    P, tri = sheets(t)
    light = np.full((SH, SH), -1e9, np.float32)
    lx, ld = lampward(P)
    hide(light, lx, ld, tri)
    depth = np.full((H, W), -1e9, np.float32)
    for q in (P, P * [1, -1, 1] + [0, 2 * F.FLOOR, 0]):
        sx, sd = project(q, eye, R)
        hide(depth, sx, 1 / sd, tri)

    landed = sum(int(np.sum(np.broadcast_to(land, p.n) > .98)) for (_, land), p in zip(laid, WHO))
    board, spout = panel(t, seen, landed, sum(p.n for p in WHO))

    XY, NEAR, RT, UP, TL, CO = [], [], [], [], [], []
    for ((p, along, up, n), land), part, col, luck, (flip, lean), (x0, x1, y0) in zip(laid, WHO, PAINTS, LUCK, TURN, spout):
        land = np.broadcast_to(land, part.n)
        go = land > 0
        p, along, up, n, land, col, luck, tile = p[go], along[go], up[go], n[go], land[go][:, None], col[go], luck[go], part.tile[go]
        if not len(p): continue
        flip, lean = flip[go], lean[go]
        if part is F.BLOOM: flip, lean, col = flip + part.tumble[go], lean + part.tumble[go] * .4, col * part.fade[go][:, None]
        flip = flip + (1 - land[:, 0]) * (luck[:, 3] - .5) * 9          # tumbling on the way in
        lean = lean + (1 - land[:, 0]) * (luck[:, 2] - .5) * 9
        bright, shade = lit(p, n, light, eye)
        c = col * bright[:, None] * lerp(np.array([1., .72, .86]), 1, shade[:, None] if part.kind == "petal" else 1)
        flying = land < .999
        for mirror in (False, True):
            m = np.array([1, -1, 1]) if mirror else np.ones(3)
            q, a, b = p * m + ([0, 2 * F.FLOOR, 0] if mirror else 0), along * m, up * m
            xy, d = project(q, eye, R)
            S = F.EM * FOCAL / d[:, None]
            e = .01
            ra, ub = (project(q + a * e, eye, R)[0] - xy) / e * F.EM, (project(q + b * e, eye, R)[0] - xy) / e * F.EM
            fit = lambda v: v * np.clip(np.linalg.norm(v, axis=1, keepdims=True), .62 * S, 1.04 * S) / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-6)
            ra, ub = fit(ra), fit(ub)
            turn = np.where(ra[:, :1] * ub[:, 1:] - ra[:, 1:] * ub[:, :1] > 0, -1, 1) * (-1 if mirror else 1)     # never print a letter backwards
            ra = ra * np.where(turn < 0, -1, 1)
            side = np.stack([ra[:, 1], -ra[:, 0]], 1) * (-1 if mirror else 1)
            sin = np.abs(ra[:, :1] * ub[:, 1:] - ra[:, 1:] * ub[:, :1]) / (S * S)
            ub = lerp(side * .8, ub, np.clip((sin - .2) / .3, 0, 1))
            near = 1 / (d - .030)
            cc = c * (1 + .9 * np.clip(np.sin(flip), 0, 1)[:, None])         # a turning letter catches the lamp
            if flying.any() and not mirror:
                # from the line of code that is running, along an arc, to its place
                k = land ** .55
                src = np.stack([lerp(x0, x1, luck[:, 0]), np.full(len(xy), y0)], 1)
                arc = np.sin(np.pi * k) * np.stack([(luck[:, 1] - .5) * 760, (luck[:, 2] - .7) * 160], 1)
                xy = lerp(src, xy, k) + arc
                flat = smooth(.72, 1, land)
                ra, ub = lerp(S * [1, 0], ra, flat), lerp(S * [0, -1], ub, flat)
                near = np.where(flying[:, 0], 1e3, near)
                cc = lerp(lerp(np.array([1., .80, .80]) * .8, col, .55) * (1 - .65 * part.hidden[go][:, None]), c, smooth(.6, 1, land)) * smooth(0, .10, land) * lerp(.55, 1, smooth(.5, 1, land))
            cs, sn, face = np.cos(lean)[:, None], np.sin(lean)[:, None], np.cos(flip)[:, None]
            face = np.where(np.abs(face) < .12, .12, face)
            ra, ub = (ra * cs + ub * sn) * face, ub * cs - ra * sn
            if mirror:
                drop = np.clip((F.FLOOR - q[:, 1]) / 1.6, 0, 1)[:, None]
                xy = xy + np.stack([np.sin(q[:, 1] * 15 + t * 2) * 3.0 * (drop[:, 0] + .3), 0 * d], 1)
                cc = c * .42 * (1 - drop) ** 1.2 * smooth(.9, 1, land)
            keep = (cc.max(1) > .012)
            for L, v in zip((XY, NEAR, RT, UP, TL, CO), (xy, near, ra, ub, tile, cc)): L.append(v[keep])
    img = np.zeros((H, W, 3), np.float32)
    if XY:
        XY, NEAR, RT, UP, TL, CO = (np.concatenate(v) for v in (XY, NEAR, RT, UP, TL, CO))
        o = np.argsort(NEAR, kind="stable")
        f4 = lambda v: np.ascontiguousarray(v[o], np.float32)
        stamp(img, depth, f4(XY), f4(NEAR), f4(RT), f4(UP), np.ascontiguousarray(TL[o]), f4(CO), *F.TILES)

    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    glow = cv2.GaussianBlur(small, (0, 0), 5) * .16 + cv2.GaussianBlur(small, (0, 0), 16) * .10
    img = img * 1.5
    img += 1.5 * cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR)
    img = np.where(img > .7, 1 - .3 * np.exp(-(img - .7) / .3), img) * (1 - smooth(F.SECONDS - .45, F.SECONDS - .03, t))
    img = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)
    img[:640] = cv2.add(img[:640], (board * float(1 - smooth(F.SECONDS - .45, F.SECONDS - .03, t))).astype(np.uint8))
    return img


def reel(job):
    """Film frames [a, b). Falling petals are simulated from the start so both halves agree."""
    a, b, path = job
    F.reset()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(F.FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for i in range(int(F.CUES[5][0] * F.FPS), b):
        if i < a: draw(i / F.FPS, warm=True)
    for i in range(a, b): ff.stdin.write(draw(i / F.FPS).tobytes())
    ff.stdin.close(); ff.wait()


def still(t):
    F.reset()
    for i in range(int(F.CUES[5][0] * F.FPS), int(t * F.FPS)): draw(i / F.FPS, warm=True)
    return draw(int(t * F.FPS) / F.FPS)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for t in map(float, sys.argv[1:]): Image.fromarray(still(t)).save(OUT / f"still-{t:g}.png")
    else:
        n, jobs = int(F.SECONDS * F.FPS), 6
        cut = np.linspace(0, n, jobs + 1).astype(int)
        parts = [(a, b, str(OUT / f"part{i}.mp4")) for i, (a, b) in enumerate(zip(cut, cut[1:]))]
        with Pool() as pool: pool.map(reel, parts, chunksize=1)
        (OUT / "parts.txt").write_text("".join(f"file '{Path(p[2]).name}'\n" for p in parts))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(OUT / "parts.txt"), "-c", "copy", "-movflags", "+faststart", str(OUT / "flower.mp4")], check=True)
        for p in parts: Path(p[2]).unlink()
        (OUT / "parts.txt").unlink()
        print("flower.mp4 is ready")

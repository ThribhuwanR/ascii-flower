"""A flower made of "I love you" in 27 languages. Nothing but letters, drawn live.

    drag a petal    pull it off, throw it          space   blow from underneath
    drag anywhere   turn                           click   letters flip over
    scroll          zoom                           R       grow again
    F               full screen                    M       full or faded reflection
    Esc             quit
"""
import ctypes, json, sys, time
from pathlib import Path
import numpy as np
import glfw
import OpenGL
OpenGL.ERROR_CHECKING = "--check" in sys.argv      # much faster without
from OpenGL.GL import *
from OpenGL.GL import shaders

FLOOR = -1.45
EM = 0.047                # height of a letter; the bloom is about 2 wide
PETALS, FALL = 32, 6      # petals in the bloom, and how many drop by themselves
STEM_R = 0.052
PETAL, LEAF, STEM = 0, 1, 2
KEY = np.array([-.60, .72, .50]) / np.linalg.norm([-.60, .72, .50])

_npz = np.load(Path(__file__).parent / "letters.npz")
SHEET, PHRASES = _npz["sheet"], json.loads(str(_npz["phrases"]))
rng = np.random.default_rng(27)


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, t):
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bend(y):
    return 0.10 * np.sin(y * 1.25), 0.05 * np.sin(y * 1.9)


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


# ------------------------------------------------------------ the plant

def petals():
    out = []
    for i in range(PETALS):
        t, j = i / (PETALS - 1), lambda: rng.random() * 2 - 1
        a, e = lerp(.20, .84, t), lerp(-.10, -.40, t)
        ao, eo = lerp(.14, 1.28, t) + .06 * j(), lerp(-.70, 2.0, t ** .95) + .12 * j()
        out.append(dict(kind=PETAL, phi=i * 2.39996 + .15 * j(), L=lerp(.52, 1.10, t ** .8), W=lerp(.24, .72, t ** .7),
                        r0=lerp(.02, .09, t), heart=1 - t, bud=[a, e - a, 0, lerp(.15, .42, t)],
                        open=[ao, eo - ao, .2 * rng.random(), lerp(.20, .68, t)], ruffle=lerp(.012, .045, t),
                        phase=rng.random() * 9, base=[0, lerp(.16, 0, t), 0], tint=rng.random(), due=0))
    return out


def leaves():
    out = []
    for y, phi, L, W, due in ((-.42, .5, .62, .15, 2.9), (-.74, 3.4, .74, .18, 3.05), (-1.04, 5.5, .82, .19, 3.2)):
        x, z = bend(y)
        out.append(dict(kind=LEAF, phi=phi, L=L, W=W, r0=.04, bud=[.1, 2.6, 2.0, .10], open=[.70, .85, .3, .30], ruffle=.02,
                        phase=phi * 3, base=[x, y, z], due=due, tint=.6, heart=0))
    for i in range(5):
        out.append(dict(kind=LEAF, phi=i * 1.2566 + .3, L=.40, W=.10, r0=.05, bud=[.9, -1.0, 0, .3], open=[1.45, .8, 0, .3],
                        ruffle=.01, phase=i, base=[0, -.02, 0], due=3.5, tint=.4, heart=0))
    return out


STALK = dict(kind=STEM, phi=0, L=-FLOOR, W=0, r0=STEM_R, bud=[0, 0, 0, 1], open=[0, 0, 0, 1], ruffle=0, phase=0, base=[0, 0, 0], due=0, tint=.4, heart=0)
PARTS = petals() + leaves() + [STALK]


def profile(kind, v):
    v = np.clip(v, 1e-4, 1)
    return np.sin(np.pi * v ** 0.75) if kind == LEAF else 0.12 + 0.88 * np.sin(v * np.pi / 2) ** 0.85


def runs(length, em):
    """Fill one line with whole phrases, spaced to reach both ends. Yields (tile, width, centre, phrase centre)."""
    size = lambda p: sum(a for _, a in p) * em
    line, left = [], length
    while fits := [p for p in PHRASES if size(p) <= left]:
        line.append(fits[rng.integers(len(fits))])
        left -= size(line[-1]) + 0.40 * em
    if not line:
        one = PHRASES[rng.integers(9)]
        while one and size(one) > length:
            one = one[:-1]
        line, left = [one], length - size(one)
    gap = 0.40 * em + max(left + 0.40 * em, 0) / max(len(line) - 1, 1)
    x = left / 2 if len(line) == 1 else 0
    for p in line:
        at = x
        for tile, a in p:
            if tile >= 0:
                yield tile, a, at + a * em / 2, x + size(p) / 2
            at += a * em
        x = at + gap


def weave():
    """Every letter: part, u, phrase centre, row | tile, width, lean, luck x5"""
    out = []
    for who, s in enumerate(PARTS):
        if s["kind"] == STEM:
            for c in range(7):
                for tile, a, x, _ in runs(-FLOOR + .02, EM):
                    out.append((who, c * 2 * np.pi / 7, 0, x / -FLOOR, tile, a))
            continue
        lines = int(s["L"] / (EM * 0.98))
        for j in range(lines):
            row = (j + 0.75) / lines
            half = s["W"] * profile(s["kind"], row * 0.93) * 0.98
            for tile, a, x, mid in runs(2 * half, EM):
                out.append((who, x / half - 1, mid / half - 1, row, tile, a))
    a = np.array(out, np.float32)
    n = len(a)
    lean, kind = rng.normal(0, .11, n), rng.random(n)       # hand-set type: a little off, some leaning, a few upside down
    some, few = kind > .84, kind > .95
    lean[some] = rng.choice([-1, 1], some.sum()) * rng.uniform(.4, 1.0, some.sum())
    lean[few] = rng.choice([np.pi / 2, -np.pi / 2, np.pi], few.sum())
    return np.hstack([a, lean[:, None], rng.random((n, 5))]).astype(np.float32)


def grid():
    """The invisible sheets. They draw nothing, only hide the letters behind them."""
    V, T, nu, nv = [], [], 17, 15
    i = np.arange((nu - 1) * (nv - 1)); a = i // (nu - 1) * nu + i % (nu - 1)
    tri = np.concatenate([np.stack([a, a + 1, a + nu], 1), np.stack([a + 1, a + nu + 1, a + nu], 1)])
    for who, s in enumerate(PARTS):
        u, w = np.meshgrid(np.linspace(0, 2 * np.pi, nu) if s["kind"] == STEM else np.linspace(-1, 1, nu), np.linspace(.02, 1, nv))
        T.append(tri + len(V) * nu * nv)
        V.append(np.stack([0 * u.ravel() + who, u.ravel(), w.ravel()], 1))
    return np.concatenate(V).astype(np.float32), np.concatenate(T).astype(np.uint32)


# ------------------------------------------------------------ shaders

COMMON = """#version 330 core
uniform sampler2D uParts, uBody;
uniform mat4 uView, uProj;
uniform vec3 uEye, uKey;
uniform float uT, uClock, uGust, uFlip, uMirror, uRegrow, uFull;
const float PI = 3.14159265, FLOOR = %.4f, EM = %.4f;
vec4 A, B, C, D, E;  float gO;            // the part being drawn, and how far open it is
float ease(float a, float b, float x){ return smoothstep(a, b, x); }
vec4 part(int i, int who){ return texelFetch(uParts, ivec2(i, who), 0); }
vec4 body(int i, int who){ return texelFetch(uBody, ivec2(i, who), 0); }
void load(int who){ A = part(0,who); B = part(1,who); C = part(2,who); D = part(3,who); E = part(4,who); }
float wide(float v){ v = clamp(v, 1e-4, 1.);
  return D.x > .5 ? sin(PI*pow(v,.75)) : .12+.88*pow(sin(v*PI*.5),.85); }

vec3 surf(float u, float row){
  if (D.x > 1.5) { float y = FLOOR*(1.-row);
    return vec3(.10*sin(y*1.25), y, .05*sin(y*1.9)) + vec3(cos(u),0,sin(u))*A.w; }
  vec4 S = mix(B, C, gO);
  float v = row*(D.x < .5 ? 1.-.30*pow(abs(u),2.5) : 1.), r = A.w, y = 0., dv = v/7., th;
  for (int i = 0; i < 7; i++) { float q = (float(i)+.5)*dv; th = S.x+S.y*q+S.z*q*q*q; r += sin(th)*dv*A.y; y += cos(th)*dv*A.y; }
  th = S.x+S.y*v+S.z*v*v*v;
  float k = u*A.z*wide(v)/S.w;
  float d = S.w*(1.-cos(k)) + D.z*v*v*(sin(u*5.+D.w)+.5*sin(u*9.+D.w*2.3+v*4.));
  d += v*v*(.008*sin(uClock*1.1+D.w*2.+u*2.) + uGust*.05*sin(uClock*12.+D.w*3.+u*3.-v*4.));
  float lat = S.w*sin(k); r -= cos(th)*d; y += sin(th)*d;
  float c = cos(A.x), s = sin(A.x);
  return vec3(r*c-lat*s, y, r*s+lat*c) + E.xyz;
}
float openness(){
  if (D.x > .5) return ease(.3, 1.9, uT-E.w);
  float o = ease(0., 1., ease(7.7, 11.2, uT)*1.65 - .65*D.y);
  return o*(1.-uGust*.30*(1.-D.y)*(1.+.3*sin(uClock*13.+D.w*2.)));
}
mat3 turned(int who){ return mat3(body(1,who).xyz, body(2,who).xyz, body(3,who).xyz); }
float mirrored(float high){            // how much of something this far above the floor shows in it
  return mix(.62*pow(1.-clamp(high/1.6,0.,1.),1.2), mix(.92,.52,smoothstep(0.,2.0,high)), uFull); }
vec3 sway(vec3 p){ float up = smoothstep(FLOOR, .6, p.y); up *= up;
  return p + vec3(.028*sin(uClock*.7), 0., .020*sin(uClock*.53+1.))*up + vec3(0., uGust*.05*up, 0.); }
""" % (FLOOR, EM)

VS_SHEET = COMMON + """
layout(location=0) in vec3 a;
void main(){
  int who = int(a.x+.5); load(who);
  vec4 X = body(0, who); bool loose = X.w > .5 && uRegrow < .5;
  gO = loose ? body(1,who).w : openness();
  float reach = D.x > 1.5 ? 1. : D.x > .5 ? ease(.2,.9,uT-E.w) : loose ? 1. : clamp((uT-4.75)/2.6, 0., 1.);
  vec3 p;
  if (D.x > 1.5) { float top = min(mix(FLOOR, .36, ease(.4,3.,uT)), .02); p = surf(a.y, a.z*(top-FLOOR)/(-FLOOR)); p.xz -= vec2(cos(a.y),sin(a.y))*.005; }
  else p = surf(a.y, a.z*reach);
  if (loose) { vec3 home = surf(0., .55); p = turned(who)*(p-home) + X.xyz; }
  else p = sway(p + (X.w > .5 ? vec3(0) : X.xyz*ease(0.,.75,a.z)));
  if (uMirror > .5) p.y = 2.*FLOOR-p.y;
  gl_Position = reach < .001 ? vec4(2,2,2,1) : uProj*(uView*vec4(p,1));
}"""
FS_SHEET = "#version 330 core\nvoid main(){}"

VS = COMMON + """
layout(location=0) in vec4 a;             // part, u, phrase centre, row
layout(location=1) in vec4 b;             // tile, width, lean, luck
layout(location=2) in vec4 luck;
uniform sampler2D uShadow; uniform mat4 uLamp; uniform float uFlown;
out vec2 vUv; out vec4 vCol;
struct Frame { vec3 p, along, up, n; };

Frame at(float u, float mid, float row, bool loose, int who){
  const float e = 4e-3; Frame f; mat3 R = mat3(1); vec3 home = vec3(0), place = vec3(0);
  if (loose) { R = turned(who); home = surf(0., .55); place = body(0,who).xyz; }
  vec3 m = surf(mid, row), mu = surf(mid+e, row), mr = surf(mid, row+e), n = R*cross(mu-m, mr-m);
  if (dot(n, uEye-(R*(m-home)+place)) < 0.) u = 2.*mid-u;                 // from behind, set the phrase the other way round so it still reads
  vec3 p = surf(u,row), pu = surf(u+e,row), pr = surf(u,row+e);
  f.p = R*(p-home)+place; f.along = normalize(R*(pu-p)); f.up = normalize(R*(pr-p)); f.n = normalize(cross(f.along,f.up));
  return f;
}
vec2 onscreen(vec3 dir, vec3 v){ vec3 d = mat3(uView)*dir; return d.xy + d.z*v.xy/(-v.z); }
vec2 fit(vec2 v){ float l = length(v)+1e-5; return v*clamp(l,.62,1.04)/l; }

void main(){
  int who = int(a.x+.5); load(who);
  vec4 X = body(0,who); bool petal = D.x < .5, stalk = D.x > 1.5, off = petal && X.w > .5;
  float row = a.w, land; Frame f, g; vec3 src;
  float o = openness();
  if (stalk) {
    gO = 1.; float y = FLOOR*(1.-row);
    f.p = surf(a.y,row); f.along = vec3(0,1,0); f.n = vec3(cos(a.y),0,sin(a.y)); f.up = vec3(-f.n.z,0,f.n.x);
    land = ease(0.,.30, mix(FLOOR,.36,ease(.4,3.,uT))-y);
  } else {
    bool loose = off && uRegrow < .5;
    gO = loose ? body(1,who).w : o;
    f = at(a.y, a.z, row, loose, who);
    if (petal && !loose) f.p += X.xyz*(uRegrow > .5 ? 0. : ease(0.,.75,row));
    land = petal ? ease(0.,.9, uT-mix(4.,6.3,row)-b.w*.7) : ease(0.,.7,uT-E.w-b.w*.3);
    if (!loose) f.p = sway(f.p);
  }
  if (stalk) f.p = sway(f.p);
  bool back = off && uRegrow > .5;
  if (land <= 0. && !back) { gl_Position = vec4(2,2,2,1); return; }

  // Letters come up out of the mirror around the foot of the stem and circle in to their place.
  float w = luck.x*2.*PI, r = .10+1.15*sqrt(luck.y);
  src = vec3(cos(w)*r, FLOOR, sin(w)*r);
  if (back) { gO = body(1,who).w; g = at(a.y,a.z,row,true,who); src = g.p; }
  float k = land, hump = sin(PI*k), flat_ = ease(.72,1.,land);
  vec3 p = mix(src, f.p, vec3(k, pow(k,.8), k));
  if (k < 1.) { float s = hump*(.5+1.1*luck.z), c = cos(s), n = sin(s); p.xz = mat2(c,n,-n,c)*p.xz*(1.+.45*hump*(luck.y-.2)); }
  if (back) { float early = 1.-ease(0.,.10,land); if (early > flat_) { f.along = g.along; f.up = g.up; f.n = g.n; flat_ = early; } }

  // colour and light
  vec3 col;
  if (petal) { col = mix(mix(vec3(.80,.08,.26),vec3(1.,.34,.48),ease(.1,.6,row)), vec3(1.,.80,.80), ease(.5,1.05,row)*(.6+.4*D.y*0.+.4*part(5,who).x));
    col *= .88+.2*part(5,who).x; }
  else col = mix(vec3(.08,.50,.34), vec3(.55,.95,.72), (stalk ? row*.5 : row)*.9);
  vec3 q = (uLamp*vec4(p,1)).xyz*.5+.5; float sh = 0.;
  for (int i = 0; i < 12; i++) { float ang = float(i)*2.4, rad = sqrt((float(i)+.5)/12.)*.013;
    sh += textureLod(uShadow, q.xy+vec2(cos(ang),sin(ang))*rad, 0.).r > q.z-.007 ? 1. : 0.; }
  sh /= 12.;
  vec3 n = f.n*(dot(f.n,uEye-p) < 0. ? -1. : 1.); float nl = dot(n,uKey);
  float bright = .34+(.14+.86*sh)*(.92*ease(-.25,1.,nl)+.42*ease(0.,.9,-nl));
  vec3 lit = col*bright*(petal ? mix(vec3(1.,.72,.86),vec3(1),sh) : vec3(1));
  float hidden = petal ? ease(.25,.6,D.y) : 0.;
  vec3 air = mix(vec3(.80,.62,.64), col, .55)*(1.-.70*hidden)*.72;
  float out_ = back ? ease(0.,.08,land) : 1.;
  lit = mix(mix(lit, air, out_), lit, ease(.6,1.,land));
  if (!back) lit *= ease(0.,.10,land);

  // stand the letter on its surface, but never let it get too thin to read
  vec3 m = vec3(1, uMirror > .5 ? -1. : 1., 1);
  p *= m; if (uMirror > .5) { p.y += 2.*FLOOR; }
  vec3 v = (uView*vec4(p,1)).xyz;
  float side = uMirror > .5 ? -1. : 1.;
  vec2 x = fit(onscreen(f.along*m, v)), y = fit(onscreen(f.up*m, v));
  float cr = x.x*y.y-x.y*y.x; x *= (cr > 0. ? 1. : -1.)*side;
  y = mix(vec2(-x.y,x.x)*side*.8, y, clamp((abs(cr)-.2)/.3,0.,1.));
  x = mix(vec2(1,0), x, flat_); y = mix(vec2(0,side), y, flat_);

  float reach = (uClock-uFlip)/.8-row-b.w*.7, flip = petal ? 2.*PI*ease(0.,.8,reach) : 0., lean = b.z+.3*sin(flip);
  flip += (1.-land)*(luck.z-.5)*9.; lean += (1.-land)*(luck.x-.5)*9.;
  lit *= 1.+.9*clamp(sin(flip),0.,1.);
  float cs = cos(lean), sn = sin(lean), face = cos(flip); if (abs(face) < .12) face = .12;
  vec2 x2 = (x*cs+y*sn)*face, y2 = y*cs-x*sn;

  vec2 q2 = vec2(gl_VertexID&1, gl_VertexID>>1);
  float hw = min(b.y*.5+.12, 1.70); vec2 e = vec2((q2.x*2.-1.)*hw, mix(-.74,.70,q2.y));
  v += normalize(-v)*.032 + vec3(x2*e.x+y2*e.y, 0)*EM;
  if (uMirror > .5) lit *= mirrored(FLOOR-p.y)*ease(.0,.3,land);
  int tile = int(b.x+.5); vec2 o2 = vec2(float(tile%%9)*224., float(tile/9)*96.);
  vUv = (o2+vec2(112.+64.*e.x, 46.-64.*e.y))/2048.;
  vCol = vec4(lit*1.5, 1.);
  gl_Position = max(lit.r,max(lit.g,lit.b)) < .008 ? vec4(2,2,2,1) : uProj*vec4(v,1);
}""".replace("%%", "%")
FS = """#version 330 core
uniform sampler2D uTiles; in vec2 vUv; in vec4 vCol; out vec4 o;
void main(){ vec2 d = fwidth(vUv)*2048.; float lod = max(0., log2(max(d.x,d.y)));
  float c = min(1., texture(uTiles,vUv).r*(1.15+lod*.22)); if (c < .02) discard; o = vec4(vCol.rgb, c); }"""

VS_FULL = "#version 330 core\nout vec2 uv; void main(){ uv = vec2(gl_VertexID&1,gl_VertexID>>1)*2.; gl_Position = vec4(uv*2.-1.,0,1); }"
FS_BLUR = """#version 330 core
uniform sampler2D uA; uniform vec2 uD; in vec2 uv; out vec4 o;
void main(){ vec3 c = vec3(0); float s = 0.; for (int i = -6; i <= 6; i++) { float w = exp(-float(i*i)/12.); c += texture(uA,uv+uD*float(i)).rgb*w; s += w; } o = vec4(c/s,1); }"""
# The floor: still black water. Everything upside down was drawn on its own; here it is seen in the surface,
# so ripples bend it, more the higher up the thing it shows, and it goes soft with height like polished stone.
FS_FLOOR = """#version 330 core
uniform sampler2D uA, uB; uniform mat4 uBack, uVP, uRings, uRings2; uniform vec3 uEye; uniform float uClock, uGust, uFloor, uGlow;
in vec2 uv; out vec4 o;
vec2 wave(vec2 a, float f, float w, float s, vec2 p){ a = normalize(a); return a*cos(dot(a,p)*f+uClock*w)*s; }
vec2 slope(vec2 p, out float ring){
  vec2 g = wave(vec2(1,.35),4.1,.7,.0050,p)+wave(vec2(-.4,1),6.3,-.9,.0045,p)+wave(vec2(.8,-1),10.7,1.3,.0030,p)+wave(vec2(-1,-.2),17.,1.9,.0018,p);
  float d = length(p)+1e-3; g += uGust*(p/d*cos(d*15.-uClock*11.)*.030*exp(-d*.5) + wave(vec2(1,.8),23.,5.,.010,p));
  ring = 0.;
  for (int i = 0; i < 8; i++) { vec4 q = i < 4 ? uRings[i] : uRings2[i-4]; if (q.w <= 0. || q.z > 5.) continue;
    vec2 e = p-q.xy; float l = length(e)+1e-3, x = l-.80*q.z, k = .13+.05*q.z;
    float a = q.w*exp(-q.z*.75)/(1.+.5*l)*exp(-x*x/(k*k))*smoothstep(0.,.15,q.z);
    g += e/l*a*cos(x*24.)*.12; ring += a*max(0.,cos(x*24.)); }
  return g;
}
void main(){
  vec4 h = uBack*vec4(uv*2.-1.,1,1); vec3 d = normalize(h.xyz/h.w-uEye);
  if (d.y > -.004) discard;
  vec3 F = uEye+d*(uFloor-uEye.y)/d.y; float ring; vec2 g = slope(F.xz, ring);
  g /= 1.+.10*dot(F.xz,F.xz);
  // how high up the plant this bit of floor is showing
  float away = length(F.xz), up = away*(-d.y)/max(length(d.xz),.05), L = clamp(away, .04, 3.);
  vec3 r = reflect(d, normalize(vec3(-g.x,1,-g.y))); r.y = -r.y;
  vec4 c = uVP*vec4(F+r*L,1); vec2 at = c.xy/c.w*.5+.5, still = (uVP*vec4(F+d*L,1)).xy/c.w*.5+.5; at = uv+(at-still);
  vec3 sharp = texture(uA,at).rgb, soft = texture(uB,at).rgb;
  float blur = smoothstep(.15,1.9,up)*.42;
  vec3 col = sharp*(1.-blur)+soft*blur*1.25;
  col += soft*(.34+2.2*ring) + vec3(1.,.30,.46)*ring*.20*exp(-dot(F.xz,F.xz)*.10);                                        // a sheen of the flower's own light, which the rings catch
  float graze = pow(1.-abs(d.y),3.); col *= mix(.62,1.12,graze);
  col = mix(vec3(dot(col,vec3(.3,.5,.2))), col, 1.18)*vec3(1.,.93,1.03);     // deeper than the real thing, a touch cooler
  o = vec4(max(col,0.)*uGlow,1);
  vec4 q = uVP*vec4(F,1); gl_FragDepth = clamp(q.z/q.w*.5+.5,0.,1.);
}"""
FS_OUT = """#version 330 core
uniform sampler2D uA, uB, uC; in vec2 uv; out vec4 o;
void main(){ vec3 c = texture(uA,uv).rgb + texture(uB,uv).rgb*.17 + texture(uC,uv).rgb*.13;
  c = mix(c, 1.-.3*exp(-(c-.7)/.3), step(.7,c)); o = vec4(c,1); }"""


SAMPLERS = {"uParts", "uBody", "uTiles", "uShadow", "uA", "uB", "uC"}


class Program:
    def __init__(self, vs, fs):
        self.id = shaders.compileProgram(shaders.compileShader(vs, GL_VERTEX_SHADER), shaders.compileShader(fs, GL_FRAGMENT_SHADER), validate=False)
        self.where = {}

    def use(self, **values):
        glUseProgram(self.id)
        for k, v in values.items():
            if k not in self.where:
                self.where[k] = glGetUniformLocation(self.id, k)
            at = self.where[k]
            if at < 0: continue
            if k in SAMPLERS: glUniform1i(at, v)
            elif np.ndim(v) == 0: glUniform1f(at, float(v))
            elif np.shape(v) == (4, 4): glUniformMatrix4fv(at, 1, GL_TRUE, np.asarray(v, np.float32))
            elif len(v) == 2: glUniform2f(at, *map(float, v))
            else: glUniform3f(at, *map(float, v))


# ------------------------------------------------------------ loose petals

def col(name, n=PETALS):
    return np.array([PARTS[i][name] for i in range(n)], float)


PHI, LEN, WID, R0, _, RUF, PHASE = (col(k, len(PARTS) - 1) for k in ("phi", "L", "W", "r0", "heart", "ruffle", "phase"))
BUD, OPEN, BASE, HEART = col("bud", len(PARTS) - 1), col("open", len(PARTS) - 1), col("base", len(PARTS) - 1), col("heart")


def surface(who, o, u, row):
    """The shader's petal, for picking and for touching the floor. who, o: (n,)   u, row: (m,)   ->  (n, m, 3)"""
    a, b, c, cup = np.moveaxis(BUD[who] + (OPEN[who] - BUD[who]) * o[:, None], -1, 0)[..., None]
    g = lambda x: x[who][:, None]
    kind = PARTS[who[0]]["kind"]
    v = (row * (1 - .30 * np.abs(u) ** 2.5 if kind == PETAL else 1 + 0 * u))[None]
    r, y, dv = g(R0) + 0 * v, 0 * v, v / 7
    for i in range(7):
        q = (i + .5) * dv; th = a + b * q + c * q ** 3
        r, y = r + np.sin(th) * dv * g(LEN), y + np.cos(th) * dv * g(LEN)
    th = a + b * v + c * v ** 3
    k = u * g(WID) * profile(kind, v) / cup
    d = cup * (1 - np.cos(k)) + g(RUF) * v * v * (np.sin(u * 5 + g(PHASE)) + .5 * np.sin(u * 9 + g(PHASE) * 2.3 + v * 4))
    r, y, lat = r - np.cos(th) * d, y + np.sin(th) * d, cup * np.sin(k)
    cs, sn = np.cos(g(PHI)), np.sin(g(PHI))
    return np.stack([r * cs - lat * sn, y, r * sn + lat * cs], -1) + BASE[who][:, None]


GU, GR = (g.ravel() for g in np.meshgrid(np.linspace(-1, 1, 7), np.linspace(.1, 1, 7)))
HOME = (np.array([0., .02, 0.]), np.array([.55, .55, .57]))


class Petals:
    def __init__(self):
        n = PETALS
        self.off, self.open = np.zeros(n, bool), np.ones(n)
        self.x, self.v, self.w = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self.R, self.flat, self.body = np.tile(np.eye(3), (n, 1, 1)), np.zeros((n, 3)), np.zeros((n, 49, 3))
        self.tug, self.tv, self.down = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros(n, bool)

    def let_go(self, i, o, v, w):
        h = surface(np.array([i]), np.array([o]), *HOME)[0]
        self.body[i] = surface(np.array([i]), np.array([o]), GU, GR)[0] - h[0]
        self.flat[i] = unit(np.cross(h[1] - h[0], h[2] - h[0]))
        self.x[i], self.v[i], self.w[i], self.R[i], self.open[i], self.off[i] = h[0] + self.tug[i] * .8, v, w, np.eye(3), o, True
        self.tug[i] = self.tv[i] = 0

    def wind(self, gust):
        x, y, z = self.x.T
        d = np.hypot(x, z) + 1e-4
        low = 1 - smooth(FLOOR, FLOOR + 1, y)
        up = 3.3 * np.exp(-d * d / 6) * (1 - 1.3 * smooth(-.8, .5, y))
        inward = 1.8 * low * np.minimum(1, d) + 5 * np.maximum(0, d - .85)
        turn = 1.9 * np.minimum(1, 1.1 / d)
        return gust * np.stack([-x / d * inward - z / d * turn, up, -z / d * inward + x / d * turn], 1)

    def step(self, dt, gust, clock, hand):
        goal = np.zeros((PETALS, 3)); k = np.full((PETALS, 1), 150.); c = np.full((PETALS, 1), 9.)
        if hand and not self.off[hand["i"]]:
            goal[hand["i"]], k[hand["i"]], c[hand["i"]] = hand["pull"], 260, 30
        self.tv += ((goal - self.tug) * k - self.tv * c) * dt
        self.tug += self.tv * dt
        self.tug[self.off] = 0
        if not self.off.any(): return
        n = np.einsum("nij,nj->ni", self.R, self.flat)
        air = self.wind(gust)
        felt = self.v - air
        a = np.array([0, -3.4, 0]) - 5 * np.sum(felt * n, 1, keepdims=True) * n - felt / 2       # slow when flat, fast on edge
        who = np.arange(PETALS)[:, None]
        self.w += dt * (np.linalg.norm(air, axis=1, keepdims=True) * .9 + .25) * np.sin(np.array([1.9, 1.2, 1.6]) * (self.x[:, 1:2] * 2 + clock * .4) + who * 2)
        far = np.hypot(self.x[:, 0], self.x[:, 2])[:, None]
        a -= np.maximum(0, far - 1.7) * 8 * self.x * [1, 0, 1] / (far + 1e-6)                    # nothing drifts out of the picture
        if hand and self.off[hand["i"]]:
            i = hand["i"]; g = self.R[i] @ hand["local"]
            F = (hand["target"] - self.x[i] - g) * 170 - self.v[i] * 17
            a[i] += F; self.w[i] = (self.w[i] + np.cross(g, F) * dt * 2.4) * np.exp(-4 * dt)
        self.v += a * dt
        speed = np.linalg.norm(self.v, axis=1, keepdims=True)
        self.v *= np.minimum(1, 7 / (speed + 1e-9))
        self.x += self.v * dt
        low = np.einsum("nj,nmj->nm", self.R[:, 1], self.body).min(1) + self.x[:, 1]
        down = self.down = (low < FLOOR + .02) & self.off
        self.x[down, 1] += FLOOR + .02 - low[down]
        rub = np.exp(-4.5 * dt)
        self.v[down] *= np.stack([np.full(down.sum(), rub), self.v[down, 1] > 0, np.full(down.sum(), rub)], 1)
        s = np.where(n[:, 1:2] < 0, -1., 1.) * [0, 1, 0]
        self.w[down] = self.w[down] * np.exp(-7.5 * dt) + np.cross(n, s)[down] * 22 * dt
        self.w[~down] *= np.exp(-.5 * dt)
        ang = np.linalg.norm(self.w, axis=1) + 1e-9
        ax = self.w / ang[:, None]; th = np.minimum(ang, 14) * dt
        K = np.zeros((PETALS, 3, 3)); K[:, 0, 1], K[:, 0, 2], K[:, 1, 2] = -ax[:, 2], ax[:, 1], -ax[:, 0]
        K -= K.transpose(0, 2, 1).copy()
        R = np.eye(3) + np.sin(th)[:, None, None] * K + (1 - np.cos(th))[:, None, None] * K @ K
        self.R = np.where(self.off[:, None, None], R @ self.R, self.R)
        # keep rotations clean
        r0 = unit(self.R[:, 0]); r1 = unit(self.R[:, 1] - np.sum(self.R[:, 1] * r0, 1, keepdims=True) * r0)
        self.R = np.stack([r0, r1, np.cross(r0, r1)], 1)

    def texture(self):
        t = np.zeros((len(PARTS), 4, 4), np.float32)
        t[:PETALS, 0, :3] = np.where(self.off[:, None], self.x, self.tug)
        t[:PETALS, 0, 3] = self.off
        t[:PETALS, 1:, :3] = self.R.transpose(0, 2, 1)
        t[:PETALS, 1, 3] = self.open
        return t


# ------------------------------------------------------------ small letters in the air

class Motes:
    """Tiny letters that peel off the leaves, then drift out to a place of their own. The view moves past them; they never move with it."""
    N, SIZE = 2200, (.17, .34)               # how many at most, and how small (1 is a full letter)
    CALM, WINDY = 45, 170                    # letters shed per second

    FAR = 10.5                               # how far out the furthest one settles

    def __init__(self):
        n = self.N
        self.x, self.v = np.zeros((n, 3)), np.zeros((n, 3))
        self.age, self.life = np.full(n, 1e3), np.ones(n)
        self.size, self.spin, self.turn = rng.uniform(*self.SIZE, n), rng.normal(0, 1.1, n), rng.random((n, 2)) * 6.3
        self.tint, self.owed = rng.random(n), 0.0
        # its own place in the world: a direction, and a distance spread so that every zoom level has some
        way = unit(rng.normal(size=(n, 3)) * [1, .62, 1])
        self.seat = way * (.7 + (self.FAR - .7) * rng.random(n) ** 1.15)[:, None]
        self.seat[:, 1] = np.where(self.seat[:, 1] < FLOOR + .1, 2 * (FLOOR + .1) - self.seat[:, 1], self.seat[:, 1])
        self.rank, self.shown, self.scale = rng.random(n), np.ones(n), np.ones(n)
        flat = [(t, a) for p in PHRASES for t, a in p if t >= 0]
        self.tile = np.array([flat[i] for i in rng.integers(len(flat), size=n)], np.float32)
        # where they can come from: points on the leaves, with the side that faces up
        self.spots = []
        for k in range(PETALS, PETALS + 8):
            u, w = rng.uniform(-.95, .95, 300), rng.uniform(.2, 1, 300)
            at = lambda du, dw: surface(np.array([k]), np.ones(1), u + du, w + dw)[0]
            q = at(0, 0); up = unit(np.cross(at(.01, 0) - q, at(0, .01) - q))
            self.spots.append((q, up))

    def step(self, dt, gust, clock, t, view):
        self.age += dt
        settled = smooth(1.0, 5.0, self.age)
        x, y, z = self.x.T
        d = np.hypot(x, z) + 1e-4
        # what the view has left behind melts away; what it reaches again comes back, in the same place
        reach, at, eye = view
        far = np.sqrt(d * d + (y - at) ** 2)
        goal = (1 - smooth(.95, 1.25, far / reach)) * smooth(.30, .55, np.linalg.norm(self.x - eye, axis=1) / np.linalg.norm(eye - [0, at, 0]))
        inner = .05 + .17 * self.rank        # the ones close to the flower show only when you come close
        goal *= 1 - (1 - smooth(inner * .7, inner * 1.3, far / reach)) * smooth(5, 9, self.age)
        self.shown += (goal - self.shown) * (1 - np.exp(-dt * np.where(goal > self.shown, 1.6, 2.4)))
        self.scale = np.clip(far / 2.1, .45, 3.6) ** .7
        # still air is never quite still
        air = (.075 * np.maximum(1, far / 3))[:, None] * np.stack([np.sin(1.7 * y + .31 * clock + self.tint * 9), .8 * np.sin(1.3 * x + .23 * clock + self.tint * 7) - .10, np.sin(1.5 * x - .27 * clock + self.tint * 5)], 1)
        if gust > 0:
            light = (self.tint * 7.3) % 1            # some catch the wind, some barely
            up = (.25 + 1.9 * light ** 1.5) * np.exp(-d * d / 5) * (1 - smooth(-.9 + 2.2 * light, .3 + 1.8 * light, y))
            round_, out = 1.5 / (1 + d), .55 * (1 - smooth(1.4, 2.6, d))
            air += gust * np.stack([x / d * out - z / d * round_, up, z / d * out + x / d * round_], 1)
        an = clock * .018 * (1 + self.tint); c, s_ = np.cos(an), np.sin(an)
        seat = np.stack([self.seat[:, 0] * c - self.seat[:, 2] * s_, self.seat[:, 1], self.seat[:, 0] * s_ + self.seat[:, 2] * c], 1)
        air += (seat - self.x) * (.38 * settled * (1 - .85 * gust))[:, None]
        self.v += (air - self.v) * (1 - np.exp(-dt * (1.1 + 1.6 * gust)))
        self.x += self.v * dt
        self.x[:, 1] = np.maximum(self.x[:, 1], FLOOR + .02)
        self.turn += dt * np.stack([self.spin, self.spin * 1.7 + 1.2 * gust], 1) * (.35 + 1.6 * np.linalg.norm(self.v, axis=1))[:, None]
        if t > 4.8: self.owed += dt * lerp(self.CALM, self.WINDY, gust)
        k = int(self.owed); self.owed -= k
        for i in np.flatnonzero(self.age >= self.life)[:k]:
            leaf = rng.choice(8, p=[.27, .27, .27, .038, .038, .038, .038, .038])
            q, up = self.spots[leaf]; j = rng.integers(300)
            h = smooth(FLOOR, .6, q[j, 1]) ** 2
            self.x[i] = q[j] + up[j] * .01 + [.028 * np.sin(clock * .7) * h, gust * .05 * h, .020 * np.sin(clock * .53 + 1) * h]
            self.v[i] = up[j] * rng.uniform(.03, .10)
            self.age[i], self.life[i] = 0, rng.uniform(22, 44); self.shown[i] = 1

    def data(self):
        a = self.age
        live = a < self.life
        size = self.size * self.scale * smooth(0, .5, a) * (1 - smooth(self.life - 3, self.life, a))
        live &= self.shown > .02
        c = lerp(np.array([.42, .92, .66]), lerp(np.array([1., .50, .62]), np.array([1., .84, .82]), self.tint[:, None]), smooth(.6, 3.2, a)[:, None])
        c = c * (.62 + .30 * np.sin(self.turn[:, 1:]) ** 2) * self.shown[:, None]
        return np.hstack([self.x, size[:, None], self.tile, self.turn, c, 0 * size[:, None]])[live].astype(np.float32)


VS_MOTE = COMMON + """
layout(location=0) in vec4 a; layout(location=1) in vec4 b; layout(location=2) in vec4 c;
out vec2 vUv; out vec4 vCol;
void main(){
  vec3 p = a.xyz, lit = c.rgb; float side = 1.;
  if (uMirror > .5) { lit *= mix(2.6,1.7,smoothstep(0.,3.,p.y-FLOOR)); p.y = 2.*FLOOR-p.y; side = -1.; }
  vec2 q = vec2(gl_VertexID&1, gl_VertexID>>1), e = vec2((q.x*2.-1.)*min(b.y*.5+.12,1.7), mix(-.74,.70,q.y));
  float cs = cos(b.z), sn = sin(b.z), f = cos(b.w); f = abs(f) < .25 ? .25 : f;
  vec2 x = vec2(cs,sn*side)*f, y = vec2(-sn,cs*side);
  vec3 v = (uView*vec4(p,1)).xyz + vec3(x*e.x+y*e.y,0)*EM*a.w;
  int tile = int(b.x+.5);
  vUv = (vec2(float(tile%9)*224., float(tile/9)*96.)+vec2(112.+64.*e.x, 46.-64.*e.y))/2048.;
  vCol = vec4(lit*1.55, 1.);
  gl_Position = max(lit.r,lit.g) < .01 ? vec4(2,2,2,1) : uProj*vec4(v,1);
}"""


# ------------------------------------------------------------ camera

SHOTS = np.array([  # time, yaw, pitch, distance, look-at height
    [0.0, -.70, .36, 4.6, -.95], [2.8, -.42, .36, 5.4, -.55], [5.0, -.15, .36, 5.7, -.36], [7.4, .10, .36, 4.7, -.02],
    [9.7, .45, .60, 3.1, .20], [11.3, .72, .60, 4.2, .05], [13.8, 1.00, .40, 6.7, -.62], [15.4, 1.14, .35, 7.1, -.82],
    [17.4, 1.42, .31, 7.5, -.96], [20.6, 1.85, .30, 7.9, -1.02]])
END = SHOTS[-1, 0]
_M = np.gradient(SHOTS[:, 1:], SHOTS[:, 0], axis=0); _M[0] = _M[-1] = 0
FOV = np.tan(np.radians(17.5))
BLOOM = .22               # height of the middle of the flower head


def shot(t):
    T, P = SHOTS[:, 0], SHOTS[:, 1:]
    i = int(np.clip(np.searchsorted(T, t) - 1, 0, len(T) - 2))
    s = T[i + 1] - T[i]; k = np.clip((t - T[i]) / s, 0, 1)
    return (2*k**3-3*k*k+1)*P[i] + (k**3-2*k*k+k)*s*_M[i] + (3*k*k-2*k**3)*P[i+1] + (k**3-k*k)*s*_M[i+1]


def look(eye, at):
    z = unit(eye - at); x = unit(np.array([z[2], 0, -z[0]])); y = np.cross(z, x)
    m = np.eye(4); m[:3, :3] = [x, y, z]; m[:3, 3] = -m[:3, :3] @ eye
    return m


LAMP = np.diag([1 / 2.2, 1 / 2.2, -1 / 4.5, 1.]) @ look(np.array([0, -.3, 0]) + KEY * 4.5, np.array([0, -.3, 0]))
LAMP[2, 3] -= 1


# ------------------------------------------------------------ the window

class Flower:
    def __init__(self, visible=True, size=None):
        if not glfw.init(): sys.exit("Could not open a window: no display found.")
        for k, v in ((glfw.CONTEXT_VERSION_MAJOR, 3), (glfw.CONTEXT_VERSION_MINOR, 3), (glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE),
                     (glfw.OPENGL_FORWARD_COMPAT, True), (glfw.VISIBLE, visible)): glfw.window_hint(k, v)
        mode = glfw.get_video_mode(glfw.get_primary_monitor()).size
        h = int(mode.height * .84); size = size or (min(int(h * 1.15), mode.width), h)
        self.win = glfw.create_window(*size, "Flower", None, None)
        if not self.win: sys.exit("Your graphics driver does not offer OpenGL 3.3. Updating the graphics driver usually fixes this.")
        glfw.set_window_pos(self.win, max(0, (mode.width - size[0]) // 2), max(30, (mode.height - size[1]) // 2))
        glfw.make_context_current(self.win); glfw.swap_interval(1)
        self.windowed = None
        self.setup()
        for name in ("cursor_pos", "mouse_button", "scroll", "key"):
            getattr(glfw, f"set_{name}_callback")(self.win, getattr(self, "on_" + name))
        self.yaw = self.pitch = 0.0; self.zoom = 1.0; self.want = [0.0, 0.0, 1.0]
        self.clock, self.full = 0.0, 1.0; self.restart()
        self.camera(*size)

    def restart(self):
        self.t, self.cam, self.spin = 0.0, 0.0, 0.0
        self.petals, self.motes, self.hand, self.down = Petals(), Motes(), None, None
        self.rings, self.touching, self.wet = [], np.ones(PETALS, bool), np.full(PETALS, -9.0)          # ripples: x, z, when, how strong
        self.blew, self.flipped, self.regrow, self.bare = -99.0, -99.0, False, 0.0
        away = [i for i in range(PETALS - 1, 0, -1) if np.cos(PHI[i] - .37) < .55]
        self.falls = [(11.5 + .3 * k, i) for k, i in enumerate(away[:2 * FALL:2])]
        self.script = [(9.4, self.ripple), (15.3, self.blow)]
        self.want = [0.0, 0.0, 1.0]

    # --- graphics card

    def setup(self):
        glBindVertexArray(glGenVertexArrays(1))
        self.letters = weave(); self.count = len(self.letters)
        self.vao = glGenVertexArrays(1); glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, glGenBuffers(1)); glBufferData(GL_ARRAY_BUFFER, self.letters.nbytes, self.letters, GL_STATIC_DRAW)
        for i in range(3):
            glEnableVertexAttribArray(i); glVertexAttribPointer(i, 4, GL_FLOAT, False, 48, ctypes.c_void_p(16 * i)); glVertexAttribDivisor(i, 1)
        self.air = glGenVertexArrays(1); glBindVertexArray(self.air)
        self.air_data = glGenBuffers(1); glBindBuffer(GL_ARRAY_BUFFER, self.air_data); glBufferData(GL_ARRAY_BUFFER, Motes.N * 48, None, GL_DYNAMIC_DRAW)
        for i in range(3):
            glEnableVertexAttribArray(i); glVertexAttribPointer(i, 4, GL_FLOAT, False, 48, ctypes.c_void_p(16 * i)); glVertexAttribDivisor(i, 1)
        v, tri = grid(); self.tris = tri.size
        self.sheet = glGenVertexArrays(1); glBindVertexArray(self.sheet)
        glBindBuffer(GL_ARRAY_BUFFER, glGenBuffers(1)); glBufferData(GL_ARRAY_BUFFER, v.nbytes, v, GL_STATIC_DRAW)
        glEnableVertexAttribArray(0); glVertexAttribPointer(0, 3, GL_FLOAT, False, 12, None)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, glGenBuffers(1)); glBufferData(GL_ELEMENT_ARRAY_BUFFER, tri.nbytes, tri, GL_STATIC_DRAW)
        self.bare_vao = glGenVertexArrays(1)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        self.tiles = self.tex(2048, 2048, GL_R8, GL_RED, GL_UNSIGNED_BYTE, GL_LINEAR, SHEET)
        glGenerateMipmap(GL_TEXTURE_2D); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameterf(GL_TEXTURE_2D, GL_TEXTURE_LOD_BIAS, -.4)
        p = np.zeros((len(PARTS), 6, 4), np.float32)
        for i, s in enumerate(PARTS):
            p[i] = [[s["phi"], s["L"], s["W"], s["r0"]], s["bud"], s["open"], [s["kind"], s["heart"], s["ruffle"], s["phase"]], [*s["base"], s["due"]], [s["tint"], 0, 0, 0]]
        self.parts = self.tex(6, len(PARTS), GL_RGBA32F, GL_RGBA, GL_FLOAT, GL_NEAREST, p)
        self.bodies = self.tex(4, len(PARTS), GL_RGBA32F, GL_RGBA, GL_FLOAT, GL_NEAREST, np.zeros((len(PARTS), 4, 4), np.float32))
        self.shadow = self.tex(1024, 1024, GL_DEPTH_COMPONENT24, GL_DEPTH_COMPONENT, GL_FLOAT, GL_NEAREST, None)
        self.shadow_fb = glGenFramebuffers(1); glBindFramebuffer(GL_FRAMEBUFFER, self.shadow_fb)
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, self.shadow, 0); glDrawBuffer(GL_NONE); glReadBuffer(GL_NONE)
        self.Pmote = Program(VS_MOTE, FS)
        self.Pfloor = Program(VS_FULL, FS_FLOOR)
        self.P, self.Psheet, self.Pblur, self.Pout = Program(VS, FS), Program(VS_SHEET, FS_SHEET), Program(VS_FULL, FS_BLUR), Program(VS_FULL, FS_OUT)
        self.size, self.targets = None, []

    def tex(self, w, h, inner, fmt, kind, filt, data):
        t = glGenTextures(1); glActiveTexture(GL_TEXTURE7); glBindTexture(GL_TEXTURE_2D, t)
        glTexImage2D(GL_TEXTURE_2D, 0, inner, w, h, 0, fmt, kind, data)
        for k, v in ((GL_TEXTURE_MIN_FILTER, filt), (GL_TEXTURE_MAG_FILTER, filt), (GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)):
            glTexParameteri(GL_TEXTURE_2D, k, v)
        return t

    def resize(self, w, h):
        for f, t, r, *_ in self.targets:
            glDeleteFramebuffers(1, [f]); glDeleteTextures(1, [t])
            if r: glDeleteRenderbuffers(1, [r])
        self.targets = []
        for k in (1, 4, 4, 12, 12, 1, 4, 4):          # the picture and its glow, then the reflection and its blur
            a, b = max(1, w // k), max(1, h // k)
            f, t, r = glGenFramebuffers(1), self.tex(a, b, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, None), None
            glBindFramebuffer(GL_FRAMEBUFFER, f); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t, 0)
            if k == 1:
                r = glGenRenderbuffers(1); glBindRenderbuffer(GL_RENDERBUFFER, r); glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, a, b)
                glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, r)
            self.targets.append((f, t, r, a, b))
        self.size = (w, h)

    def bind(self, unit_, t):
        glActiveTexture(GL_TEXTURE0 + unit_); glBindTexture(GL_TEXTURE_2D, t)

    # --- things that happen

    def blow(self):
        if self.t > 8 and self.clock - self.blew > 2.6 and not self.regrow: self.blew = self.clock

    def ripple(self):
        if self.t > 8 and self.clock - self.flipped > 2.2: self.flipped = self.clock; self.ring(0, 0, 1.0)

    def ring(self, x, z, k):
        self.rings = [q for q in self.rings if self.clock - q[2] < 5][-7:] + [(float(x), float(z), self.clock, float(k))]

    def gust(self):
        s = self.clock - self.blew
        return float(smooth(0, .7, s) - smooth(2.1, 3.9, s)) if s < 5 else 0.0

    def openness(self):
        return smooth(0, 1, smooth(7.7, 11.2, self.t) * 1.65 - .65 * HEART)

    def update(self, dt):
        self.clock += dt; self.t += dt; self.cam += dt
        while self.falls and self.t >= self.falls[0][0]:
            i = self.falls.pop(0)[1]
            if not self.petals.off[i]:
                out = unit(surface(np.array([i]), np.ones(1), *HOME)[0, 0] * [1, 0, 1])
                self.petals.let_go(i, 1.0, out * .22 + [0, .25, 0], np.cross([0, 1, 0], out) * 1.1 + rng.normal(size=3) * .5)
        while self.script and self.t >= self.script[0][0]: self.script.pop(0)[1]()
        P = self.petals; fall = -P.v[:, 1].copy()
        for _ in range(2): P.step(dt / 2, self.gust(), self.clock, self.hand)
        for i in np.flatnonzero(P.down & ~self.touching):               # a petal touching down sends a ring out
            if fall[i] > .12 and self.clock - self.wet[i] > 1.5:
                self.wet[i] = self.clock; self.ring(P.x[i, 0], P.x[i, 2], np.clip(fall[i] * 1.1, .4, 1.0))
        self.touching = P.down.copy()
        self.motes.step(dt, self.gust(), self.clock, 99 if self.regrow else self.t, self.seen())
        h = self.hand
        if h and not self.petals.off[h["i"]] and np.linalg.norm(h["pull"]) > .34:
            i, o = h["i"], float(self.openness()[h["i"]])
            self.petals.let_go(i, o, h["pull"] * 3, rng.normal(size=3))
            h["local"] = h["at"] - surface(np.array([i]), np.array([o]), *HOME)[0, 0]
        # when the last petal is off, what fell gets up and weaves the next bud
        self.bare = self.bare + dt if self.petals.off.all() and not h and not self.regrow else 0.0
        if self.bare > 2.5: self.regrow, self.t = True, 3.95
        if self.regrow and self.t > 7.95: self.regrow, self.petals = False, Petals()
        if self.cam > END and not self.down: self.spin += dt * .07
        k = 1 - np.exp(-9 * dt)
        self.yaw += (self.want[0] - self.yaw) * k; self.pitch += (self.want[1] - self.pitch) * k; self.zoom += (self.want[2] - self.zoom) * k

    def seen(self):
        """How far the picture reaches around the flower, the height it looks at, and where from."""
        w, h = glfw.get_framebuffer_size(self.win)
        eye, _, _ = self.camera(max(w, 2), max(h, 2))
        return self.dist * FOV * max(max(w, 2) / max(h, 2), 1) * 1.18, self.at, eye

    def camera(self, w, h):
        yaw, pitch, dist, at = shot(self.cam)
        yaw, pitch = yaw + self.spin + self.yaw, float(np.clip(pitch + self.pitch, -.10, 1.45))
        # zoom holds on to the bloom: in goes to its heart, out keeps the plant in the middle, never the reflection
        rest = dist * max(1, .92 * h / w); dist = rest * self.zoom
        if self.zoom < 1: at = lerp(at, BLOOM - (BLOOM - at) * self.zoom ** 2.2, smooth(8, 11, self.cam))
        else: at = lerp(at, max(at, -.45), smooth(1, 1.45, self.zoom))
        self.dist, self.at = dist, float(at)
        at = np.array([0, at, 0])
        eye = at + dist * np.array([np.sin(yaw) * np.cos(pitch), np.sin(pitch), np.cos(yaw) * np.cos(pitch)])
        eye[1] = max(eye[1], FLOOR + .15)
        n, f = .05, 40.
        proj = np.array([[h / w / FOV, 0, 0, 0], [0, 1 / FOV, 0, 0], [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)], [0, 0, -1, 0]])
        return eye, look(eye, at), proj

    def draw(self):
        w, h = glfw.get_framebuffer_size(self.win)
        if w < 2 or h < 2: return
        if self.size != (w, h): self.resize(w, h)
        eye, view, proj = self.eye, self.view, self.proj = self.camera(w, h)
        self.bind(1, self.bodies); glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, 4, len(PARTS), GL_RGBA, GL_FLOAT, self.petals.texture())
        self.bind(0, self.parts); self.bind(2, self.tiles); self.bind(3, 0)
        both = dict(uParts=0, uBody=1, uEye=eye, uKey=KEY, uT=self.t, uClock=self.clock, uGust=self.gust(),
                    uFlip=self.flipped, uFull=self.full, uRegrow=float(self.regrow))
        glEnable(GL_DEPTH_TEST); glDepthMask(True); glDisable(GL_BLEND)

        glBindVertexArray(self.sheet)                                   # what the lamp sees
        glBindFramebuffer(GL_FRAMEBUFFER, self.shadow_fb); glViewport(0, 0, 1024, 1024); glClear(GL_DEPTH_BUFFER_BIT)
        self.Psheet.use(**both, uView=np.eye(4), uProj=LAMP, uMirror=0.0)
        glDrawElements(GL_TRIANGLES, self.tris, GL_UNSIGNED_INT, None)

        def full(to, prog, src, **u):
            f, _, _, a, b = to or (0, 0, 0, w, h)
            glBindVertexArray(self.bare_vao); glBindFramebuffer(GL_FRAMEBUFFER, f); glViewport(0, 0, a, b)
            for i, s in enumerate(src): self.bind(4 + i, s)
            prog.use(uA=4, **u); glDrawArrays(GL_TRIANGLES, 0, 3)
        dust = self.motes.data()
        if len(dust):
            glBindBuffer(GL_ARRAY_BUFFER, self.air_data); glBufferSubData(GL_ARRAY_BUFFER, 0, dust.nbytes, dust)
        T = self.targets
        for m, to in ((1.0, T[5]), (0.0, T[0])):                        # what the floor shows, then the real thing
            self.bind(3, 0)
            glBindFramebuffer(GL_FRAMEBUFFER, to[0]); glViewport(0, 0, w, h); glDepthMask(True); glDisable(GL_BLEND)
            glClearColor(0, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            glColorMask(False, False, False, False); glBindVertexArray(self.sheet)
            self.Psheet.use(uView=view, uProj=proj, uMirror=m); glDrawElements(GL_TRIANGLES, self.tris, GL_UNSIGNED_INT, None)
            glColorMask(True, True, True, True); glDepthMask(False)
            if m == 0:
                rings = np.zeros((8, 4))
                for i, (x, z, t0, k) in enumerate(self.rings[-8:]): rings[i] = x, z, self.clock - t0, k
                vp = proj @ view
                full(T[0], self.Pfloor, [T[5][1], T[7][1]], uB=5, uBack=np.linalg.inv(vp), uVP=vp, uRings=rings[:4].T, uRings2=rings[4:].T,
                     uEye=eye, uClock=self.clock, uGust=self.gust(), uFloor=FLOOR, uGlow=1.0)
            self.bind(3, self.shadow)
            glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glBindVertexArray(self.vao)
            self.P.use(**both, uTiles=2, uShadow=3, uLamp=LAMP, uView=view, uProj=proj, uMirror=m)
            glDrawArraysInstanced(GL_TRIANGLE_STRIP, 0, 4, self.count)
            if len(dust):
                glBindVertexArray(self.air); self.Pmote.use(uTiles=2, uFull=self.full, uView=view, uProj=proj, uMirror=m)
                glDrawArraysInstanced(GL_TRIANGLE_STRIP, 0, 4, len(dust))
            if m == 1:
                glDisable(GL_BLEND); glDisable(GL_DEPTH_TEST)
                full(T[6], self.Pblur, [T[5][1]], uD=(1 / T[6][3], 0)); full(T[7], self.Pblur, [T[6][1]], uD=(0, 1 / T[7][4]))
                glEnable(GL_DEPTH_TEST)
        glDisable(GL_BLEND); glDisable(GL_DEPTH_TEST)
                                                                        # a little glow
        for src, x, y in ((T[0], T[1], T[2]), (T[2], T[3], T[4])):
            full(x, self.Pblur, [src[1]], uD=(1 / x[3], 0)); full(y, self.Pblur, [x[1]], uD=(0, 1 / x[4]))
        full(None, self.Pout, [T[0][1], T[2][1], T[4][1]], uB=5, uC=6)

    # --- mouse and keys

    def ray(self, x, y):
        w, h = glfw.get_window_size(self.win)
        d = self.view[:3, :3].T @ np.array([(2 * x / w - 1) * FOV * w / h, (1 - 2 * y / h) * FOV, -1])
        return unit(d)

    def pick(self, x, y):
        d, P = self.ray(x, y), self.petals
        o = self.openness()
        world = surface(np.arange(PETALS), o, GU, GR)
        world[P.off] = np.einsum("nij,nmj->nmi", P.R[P.off], P.body[P.off]) + P.x[P.off][:, None]
        e = world - self.eye; t = e @ d
        miss = np.linalg.norm(e - t[..., None] * d, axis=-1)
        cost = np.where(miss < .10, t + miss, 1e9); i, j = np.unravel_index(np.argmin(cost), cost.shape)
        if cost[i, j] > 1e8: return None
        at = world[i, j]; z = -self.view[2, :3]; deep = (at - self.eye) @ z
        return dict(i=int(i), at=at, local=P.body[i, j].copy(), deep=deep, slip=at - self.eye - d * deep / (d @ z), pull=np.zeros(3), target=at)

    def on_mouse_button(self, win, button, action, mods):
        if button != glfw.MOUSE_BUTTON_LEFT: return
        x, y = glfw.get_cursor_pos(win)
        if action == glfw.PRESS:
            self.down, self.moved = (x, y), 0.0
            self.hand = self.pick(x, y) if self.t > 8 and not self.regrow else None
        elif self.down:
            if self.moved < 6:
                o, d = self.eye, self.ray(x, y); hit = o + d * (FLOOR - o[1]) / d[1] if d[1] < -.01 else None
                if self.hand is None and hit is not None and np.hypot(hit[0], hit[2]) < 6: self.ring(hit[0], hit[2], 1.0)
                else: self.ripple()
            self.down = self.hand = None

    def on_cursor_pos(self, win, x, y):
        if not self.down: return
        dx, dy = x - self.down[0], y - self.down[1]
        self.down = (x, y); self.moved += abs(dx) + abs(dy)
        if self.moved < 6: return
        h = self.hand
        if h:
            d, z = self.ray(x, y), -self.view[2, :3]
            h["target"] = self.eye + d * h["deep"] / (d @ z) + h["slip"]
            h["target"][1] = max(h["target"][1], FLOOR + .04)
            h["pull"] = h["target"] - h["at"]
        else:
            self.want[0] -= dx * .006
            base = shot(self.cam)[1]; self.want[1] = float(np.clip(self.want[1] + dy * .005, -.10 - base, 1.45 - base))

    def on_scroll(self, win, dx, dy):
        self.want[2] = float(np.clip(self.want[2] * np.exp(-dy * .12), .28, 1.7))

    def on_key(self, win, key, code, action, mods):
        if action != glfw.PRESS: return
        if key == glfw.KEY_ESCAPE: glfw.set_window_should_close(win, True)
        elif key == glfw.KEY_SPACE: self.blow()
        elif key == glfw.KEY_R: self.restart()
        elif key == glfw.KEY_M: self.full = 1.0 - self.full
        elif key in (glfw.KEY_F, glfw.KEY_F11):
            if self.windowed:
                glfw.set_window_monitor(win, None, *self.windowed, 0); self.windowed = None
            else:
                self.windowed = (*glfw.get_window_pos(win), *glfw.get_window_size(win))
                m = glfw.get_primary_monitor(); v = glfw.get_video_mode(m)
                glfw.set_window_monitor(win, m, 0, 0, v.size.width, v.size.height, v.refresh_rate)
            glfw.swap_interval(1)

    def run(self):
        last = time.perf_counter()
        while not glfw.window_should_close(self.win):
            now = time.perf_counter(); self.update(min(now - last, .05)); last = now
            self.draw(); glfw.swap_buffers(self.win); glfw.poll_events()
        glfw.terminate()


def complain(text):
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(0, text, "Flower", 0x10)
    sys.exit(text)


if __name__ == "__main__":
    print(__doc__)
    try:
        Flower().run()
    except SystemExit as e:
        if e.code: complain(str(e.code))
    except Exception:
        import traceback
        complain(traceback.format_exc()[-1500:])

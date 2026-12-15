"""Blender generator for the Gothic castle architecture (run inside Blender 5.x, see build()).

An original design on the footprints of Assets/Hogwarts/Map/HogwartsLayout.json. Every wall element (recessed
pointed windows with tracery, hood moulds, string courses, corbel tables, battlements, buttresses) is modelled in
wall space (u along the wall, v up, d outward) and mapped onto flat, octagonal or round walls, so ornament is real
geometry everywhere. LOD1 and LOD2 are re-generated with less ornament instead of decimated, so silhouettes hold.

Blender X = Unity X, Blender Y = Unity Z, Blender Z = Unity Y. Meshes are local to their building origin.
Output: Assets/Hogwarts/Models/Castle/<Id>.fbx (objects <Id>_LOD0..2) + Castle/manifest.json (position, slots).
"""
import json
import math
import os
import random
import zlib

import bpy
import numpy as np

PROJECT = os.environ.get("HOGWARTS_PROJECT", r"C:\Users\LONATH\Research_Project")
OUT = os.path.join(PROJECT, "Assets", "Hogwarts", "Models", "Castle")
SCENE = "HogwartsAssets"
CASTLE_Y, WATER_Y = 51.7, 20.0
TILE = {"Wall": 5.0, "Trim": 2.5, "Roof": 4.0, "Window": 1.6, "WindowDark": 1.6, "Wood": 2.0, "WoodDark": 2.0, "Flag": 6.0,
        "Metal": 1.0, "Gold": 1.0, "Clock": 1.0, "Grass": 6.0, "Lantern": 1.0}
pi, cos, sin, sqrt, ceil = math.pi, math.cos, math.sin, math.sqrt, math.ceil


# ------------------------------------------------------------------ frames: wall space -> local space
class Flat:
    """Plane through o with outward horizontal normal at angle a; slope raises v along u (bridge decks)."""
    seg = 1e9

    def __init__(s, o, a, slope=0.0):
        s.o, s.n, s.t, s.slope = o, (cos(a), sin(a)), (-sin(a), cos(a)), slope
        s.off = random.random() * 7

    def P(s, u, v, d):
        o, n, t = s.o, s.n, s.t
        return (o[0] + u * t[0] + d * n[0], o[1] + u * t[1] + d * n[1], o[2] + v + u * s.slope)

    def N(s, u, nu, nv, nd):
        return (nu * s.t[0] + nd * s.n[0], nu * s.t[1] + nd * s.n[1], nv)


class Cyl:
    """Vertical cylinder; u is arc length at radius r, d the distance outside r."""

    def __init__(s, o, r, nseg, taper=0.0):
        s.o, s.r, s.taper = o, r, taper
        s.seg = 2 * pi * r / nseg * 1.001
        s.off = random.random() * 7

    def P(s, u, v, d):
        a = u / s.r
        r = s.r + d - s.taper * v
        return (s.o[0] + r * cos(a), s.o[1] + r * sin(a), s.o[2] + v)

    def N(s, u, nu, nv, nd):
        a = u / s.r
        c, k = cos(a), sin(a)
        return (-nu * k + nd * c, nu * c + nd * k, nv)


class Basis:
    """Arbitrary orthonormal plane (roof slopes)."""
    seg = 1e9

    def __init__(s, o, t, w, n):
        s.o, s.t, s.w, s.n = o, t, w, n
        s.off = random.random() * 7

    def P(s, u, v, d):
        return tuple(s.o[i] + u * s.t[i] + v * s.w[i] + d * s.n[i] for i in range(3))

    def N(s, u, nu, nv, nd):
        return tuple(nu * s.t[i] + nv * s.w[i] + nd * s.n[i] for i in range(3))


# ------------------------------------------------------------------ mesh accumulator
class G:
    def __init__(s, lod):
        s.lod = lod
        s.v, s.f, s.uv, s.nr, s.m = [], [], [], [], []
        s.mats = []

    def raw(s, pts, nrm, uvs, mat):
        if mat not in s.mats:
            s.mats.append(mat)
        i = len(s.v)
        s.v.extend(pts)
        s.f.append(tuple(range(i, i + len(pts))))
        s.uv.extend(uvs)
        s.nr.extend(nrm)
        s.m.append(s.mats.index(mat))

    def face(s, fr, pts, mat, n=None, uvs=None):
        nu = nv = nd = 0.0
        k = len(pts)
        for i in range(k):
            a, b = pts[i], pts[(i + 1) % k]
            nu += (a[1] - b[1]) * (a[2] + b[2])
            nv += (a[2] - b[2]) * (a[0] + b[0])
            nd += (a[0] - b[0]) * (a[1] + b[1])
        l = sqrt(nu * nu + nv * nv + nd * nd)
        if l < 1e-7:
            return
        nu, nv, nd = nu / l, nv / l, nd / l
        if n is not None and nu * n[0] + nv * n[1] + nd * n[2] < 0:
            nu, nv, nd = -nu, -nv, -nd
            pts = pts[::-1]
            uvs = uvs[::-1] if uvs else None
        if uvs is None:
            t = TILE.get(mat, 1.0)
            au, av, ad = abs(nu), abs(nv), abs(nd)
            o = fr.off
            if ad >= au and ad >= av:
                uvs = [((p[0] + o) / t, p[1] / t) for p in pts]
            elif au >= av:
                uvs = [((p[2] + o) / t, p[1] / t) for p in pts]
            else:
                uvs = [((p[0] + o) / t, p[2] / t) for p in pts]
        s.raw([fr.P(*p) for p in pts], [fr.N(p[0], nu, nv, nd) for p in pts], uvs, mat)

    # -------------------------------------------------------------- wall-space primitives
    def rect(s, fr, u0, u1, v0, v1, d, mat, back=False):
        if u1 - u0 < 1e-4 or v1 - v0 < 1e-4:
            return
        k = max(1, ceil((u1 - u0) / fr.seg))
        n = (0, 0, -1 if back else 1)
        for i in range(k):
            a, b = u0 + (u1 - u0) * i / k, u0 + (u1 - u0) * (i + 1) / k
            s.face(fr, [(a, v0, d), (b, v0, d), (b, v1, d), (a, v1, d)], mat, n)

    def prism(s, fr, prof, u0, u1, mat, caps=True, mitre=0.0):
        """Extrude a (d, v) profile (listed bottom to top, outer side) along u; mitre widens ends by d."""
        k = max(1, ceil((u1 - u0) / fr.seg))
        for i in range(k):
            a, b = i / k, (i + 1) / k
            for j in range(len(prof) - 1):
                (d0, v0), (d1, v1) = prof[j], prof[j + 1]

                def U(t, d):
                    return (u0 - mitre * d) * (1 - t) + (u1 + mitre * d) * t
                s.face(fr, [(U(a, d0), v0, d0), (U(b, d0), v0, d0), (U(b, d1), v1, d1), (U(a, d1), v1, d1)], mat,
                       (0, d0 - d1, v1 - v0))
        if caps and not mitre:
            s.face(fr, [(u0, v, d) for d, v in prof], mat, (-1, 0, 0))
            s.face(fr, [(u1, v, d) for d, v in prof], mat, (1, 0, 0))

    def box(s, fr, u0, u1, v0, v1, d0, d1, mat, dt=None, bottom=True, back=False):
        """Box on the wall; dt = outward distance at the top (sloped, weathered top when dt < d1)."""
        prof = [(d0, v0), (d1, v0), (d1, v1), (d0, v1)] if bottom else [(d1, v0), (d1, v1), (d0, v1)]
        if dt is not None:
            prof = [(d1, v0), (d1, v1 - (d1 - dt) * 1.4), (dt, v1), (d0, v1)]
        s.prism(fr, prof, u0, u1, mat, caps=False)
        poly = [(d0, v0)] + [p for p in prof if p != (d0, v0)]
        s.face(fr, [(u0, v, d) for d, v in poly], mat, (-1, 0, 0))
        s.face(fr, [(u1, v, d) for d, v in poly], mat, (1, 0, 0))
        if back:
            s.rect(fr, u0, u1, v0, v1, d0, mat, back=True)

    def beam(s, p, q, w, mat, w2=None):
        """Square bar between two local points."""
        w2 = w if w2 is None else w2
        ax = np.subtract(q, p)
        L = np.linalg.norm(ax)
        if L < 1e-5:
            return
        ax = ax / L
        t = np.cross(ax, (0, 0, 1)) if abs(ax[2]) < 0.95 else np.array((1.0, 0, 0))
        t = t / np.linalg.norm(t)
        b = np.cross(t, ax)
        tl = TILE.get(mat, 1.0)
        c = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
        for i in range(4):
            a0, a1 = c[i], c[(i + 1) % 4]
            n = t * (a0[0] + a1[0]) / 2 + b * (a0[1] + a1[1]) / 2
            P = [np.add(p, (t * a0[0] + b * a0[1]) * w / 2), np.add(p, (t * a1[0] + b * a1[1]) * w / 2),
                 np.add(q, (t * a1[0] + b * a1[1]) * w2 / 2), np.add(q, (t * a0[0] + b * a0[1]) * w2 / 2)]
            if np.dot(np.cross(P[1] - P[0], P[3] - P[0]), n) < 0:
                P = P[::-1]
            s.raw([tuple(x) for x in P], [tuple(n)] * 4, [(0, 0), (w / tl, 0), (w / tl, L / tl), (0, L / tl)], mat)

    def revolve(s, c, prof, n, mat, phase=0.0, smooth=True):
        """Surface of revolution from (radius, z) pairs, bottom to top."""
        t = TILE.get(mat, 1.0)
        acc = 0.0
        for j in range(len(prof) - 1):
            (r0, z0), (r1, z1) = prof[j], prof[j + 1]
            sl = sqrt((r1 - r0) ** 2 + (z1 - z0) ** 2)
            if sl < 1e-6:
                continue
            rep = max(1, round(pi * (r0 + r1) / t))
            nr, nz = (z1 - z0) / sl, (r0 - r1) / sl
            for i in range(n):
                a0, a1 = phase + 2 * pi * i / n, phase + 2 * pi * (i + 1) / n
                am = (a0 + a1) / 2
                P = [(c[0] + r0 * cos(a0), c[1] + r0 * sin(a0), c[2] + z0), (c[0] + r0 * cos(a1), c[1] + r0 * sin(a1), c[2] + z0),
                     (c[0] + r1 * cos(a1), c[1] + r1 * sin(a1), c[2] + z1), (c[0] + r1 * cos(a0), c[1] + r1 * sin(a0), c[2] + z1)]
                A = [a0, a1, a1, a0] if smooth else [am] * 4
                N = [(nr * cos(a), nr * sin(a), nz) for a in A]
                u0, u1 = rep * i / n, rep * (i + 1) / n
                UV = [(u0, acc / t), (u1, acc / t), (u1, (acc + sl) / t), (u0, (acc + sl) / t)]
                idx = [0, 1, 2, 3]
                if r1 < 1e-4:
                    idx = [0, 1, 2]
                elif r0 < 1e-4:
                    idx = [0, 2, 3]
                s.raw([P[k] for k in idx], [N[k] for k in idx], [UV[k] for k in idx], mat)
            acc += sl


# ------------------------------------------------------------------ Gothic vocabulary
def arch(uc, vs, a, k, n):
    """Two-centred pointed arch, left spring -> apex -> right spring; k = radius / half width."""
    R = a * k
    th = math.acos((R - a) / R)
    L = [(uc + (R - a) - R * cos(th * i / n), vs + R * sin(th * i / n)) for i in range(n + 1)]
    return L + [(2 * uc - u, v) for u, v in L[-2::-1]]


def arch_h(a, k):
    return a * sqrt(max(0.0, 2 * k - 1))


def band(g, fr, inner, outer, d0, d1, mat, sides=True):
    """Moulding between two matching outlines, front at d1."""
    for i in range(len(inner) - 1):
        a, b, c, e = inner[i], inner[i + 1], outer[i + 1], outer[i]
        g.face(fr, [(*a, d1), (*b, d1), (*c, d1), (*e, d1)], mat, (0, 0, 1))
        if sides:
            mx, my = (c[0] + e[0] - a[0] - b[0]), (c[1] + e[1] - a[1] - b[1])
            g.face(fr, [(*c, d1), (*e, d1), (*e, d0), (*c, d0)], mat, (mx, my, 0))
            g.face(fr, [(*a, d1), (*b, d1), (*b, d0), (*a, d0)], mat, (-mx, -my, 0))


def glass(g, fr, uc, v0, vs, a, pts, d, mat):
    g.rect(fr, uc - a, uc + a, v0, vs, d, mat)
    n = len(pts) // 2
    for i in range(n):
        l0, l1, r0, r1 = pts[i], pts[i + 1], pts[-1 - i], pts[-2 - i]
        P = [(*l0, d), (*r0, d), (*r1, d), (*l1, d)] if i < n - 1 else [(*l0, d), (*r0, d), (*l1, d)]
        g.face(fr, P, mat, (0, 0, 1))


LIT = 0.30


def bay(g, fr, u0, u1, v0, v1, win=None, rnd=random, mat="Wall"):
    """One wall bay with an optional recessed pointed opening.
    win: w (width), s (sill above v0), h (sill to spring), kind lancet|tracery|slit|louvre|door|blind, k, dep."""
    if win is None or win["w"] > (u1 - u0) - 0.5:
        g.rect(fr, u0, u1, v0, v1, 0, mat)
        return
    kind = win.get("kind", "lancet")
    a, uc = win["w"] / 2, (u0 + u1) / 2
    k = win.get("k", 1.9)
    sill, vs = v0 + win["s"], v0 + win["s"] + win["h"]
    top = vs + arch_h(a, k)
    if top > v1 - 0.35:                                         # keep the apex inside the storey
        vs -= top - (v1 - 0.35)
        if vs < sill + 0.2:
            g.rect(fr, u0, u1, v0, v1, 0, mat)
            return
    lod = g.lod
    gm = "Window" if rnd.random() < LIT else "WindowDark"
    if lod == 2:                                                # flat pane just proud of the wall
        g.rect(fr, u0, u1, v0, v1, 0, mat)
        if kind != "slit":
            pts = arch(uc, vs, a, k, 1)
            glass(g, fr, uc, sill, vs, a, pts, 0.05, "WoodDark" if kind == "door" else gm if kind != "blind" else "Trim")
        return
    ns = (2 if kind == "slit" else 5 if a < 1.3 else 7) if lod == 0 else 2
    dep = win.get("dep", 0.25 if kind == "blind" else 0.45 if a < 0.8 else 0.75)
    pts = arch(uc, vs, a, k, ns)
    # wall around the opening
    kk = max(1, ceil((uc - a - u0) / fr.seg))

    def side(ua, ub, pa, pb):                                   # wall strip from a jamb edge to the bay edge
        for i in range(kk):
            t0, t1 = i / kk, (i + 1) / kk
            q = [(ua + (pa[0] - ua) * t0, pa[1], 0), (ua + (pa[0] - ua) * t1, pa[1], 0),
                 (ub + (pb[0] - ub) * t1, pb[1], 0), (ub + (pb[0] - ub) * t0, pb[1], 0)]
            g.face(fr, q, mat, (0, 0, 1))
    side(u0, u0, (uc - a, sill), (uc - a, vs))
    side(u1, u1, (uc + a, sill), (uc + a, vs))
    for i in range(ns):
        side(u0, u0, pts[i], pts[i + 1])
        side(u1, u1, pts[-1 - i], pts[-2 - i])
    apex = pts[ns]
    side(u0, u0, (uc, apex[1]), (uc, v1))
    side(u1, u1, (uc, apex[1]), (uc, v1))
    if sill > v0 + 0.01:
        side(u0, u0, (uc - a, v0), (uc - a, sill))
        side(u1, u1, (uc + a, v0), (uc + a, sill))
        g.rect(fr, uc - a, uc + a, v0, sill, 0, mat)
    # two-order reveal
    out = [(uc - a, sill)] + pts + [(uc + a, sill)]
    sh = 0.82 if a > 0.5 else 0.9
    ai = a * sh
    pin = arch(uc, vs, ai, k, ns)
    inn = [(uc - ai, sill)] + pin + [(uc + ai, sill)]
    orders = [(out, 0, out, -dep * 0.4), (out, -dep * 0.4, inn, -dep * 0.4), (inn, -dep * 0.4, inn, -dep)] if lod == 0 and kind != "slit" \
        else [(out, 0, inn, -dep)]
    for A, da, B, db in orders:
        for i in range(len(A) - 1):
            p, q, r, t = A[i], A[i + 1], B[i + 1], B[i]
            mx, my = uc - (p[0] + q[0]) / 2, (sill + vs) / 2 - (p[1] + q[1]) / 2
            if da == db:
                g.face(fr, [(*p, da), (*q, da), (*r, db), (*t, db)], "Trim", (0, 0, 1))
            else:
                if i == 0 or i == len(A) - 2:
                    my = 0
                g.face(fr, [(*p, da), (*q, da), (*r, db), (*t, db)], "Trim", (mx, my if my < 0 else 0, 0.01))
    g.face(fr, [(uc - a, sill, 0), (uc + a, sill, 0), (uc + ai, sill, -dep), (uc - ai, sill, -dep)], "Trim", (0, 1, 0))
    fill = {"door": "WoodDark", "blind": "Wall", "slit": "WindowDark", "louvre": "WoodDark"}.get(kind, gm)
    glass(g, fr, uc, sill, vs, ai, pin, -dep, fill)
    if lod == 0:
        if kind == "louvre":
            n = int((vs - sill) / 0.55)
            for i in range(n):
                v = sill + 0.2 + i * 0.55
                g.prism(fr, [(-dep + 0.35, v), (-dep + 0.35, v + 0.06), (-dep, v + 0.4)], uc - ai, uc + ai, "Wood", caps=False)
            g.box(fr, uc - 0.12, uc + 0.12, sill, apex[1] - 0.5, -dep, -dep + 0.42, "Trim")
        if kind in ("lancet", "tracery") and a >= 0.55:
            lights = win.get("lights", 2 if a < 1.5 else 3 if a < 2.1 else 4)
            mw = 0.14 if a < 1.5 else 0.2
            dm = -dep + (0.16 if a < 1.5 else 0.26)
            lw = 2 * ai / lights
            sub = lw / 2
            for i in range(1, lights):
                um = uc - ai + lw * i
                hm = vs if lights == 2 else vs + arch_h(ai, k) * (0.62 if abs(i - lights / 2) < 0.6 else 0.3)
                g.box(fr, um - mw / 2, um + mw / 2, sill, hm, -dep, dm, "Trim", bottom=False)
            for tv in range(1, int((vs - sill) / 3.2) + 1):
                v = sill + (vs - sill) * tv / (int((vs - sill) / 3.2) + 1)
                g.box(fr, uc - ai, uc + ai, v - mw / 2, v + mw / 2, -dep, dm - 0.02, "Trim")
            sv = vs - (0 if lights == 2 else sub * 0.4)
            for i in range(lights):
                ucl = uc - ai + lw * (i + 0.5)
                band(g, fr, arch(ucl, sv, sub - mw / 2, 1.9, 3), arch(ucl, sv, sub + mw / 2, 1.9, 3), -dep, dm, "Trim", sides=a > 1)
            if a >= 0.9:
                cr = ai * (0.34 if lights == 2 else 0.4)
                cv = vs + arch_h(ai, k) * (0.66 if lights == 2 else 0.58)
                m = 12
                ring = [(cos(2 * pi * i / m), sin(2 * pi * i / m)) for i in range(m + 1)]
                band(g, fr, [(uc + x * (cr - mw), cv + y * (cr - mw)) for x, y in ring], [(uc + x * cr, cv + y * cr) for x, y in ring], -dep, dm + 0.03, "Trim")
                if a > 1.4:
                    for q in range(4):
                        x, y = cos(q * pi / 2 + pi / 4), sin(q * pi / 2 + pi / 4)
                        g.beam(fr.P(uc, cv, dm - 0.05), fr.P(uc + x * cr, cv + y * cr, dm - 0.05), mw * 0.8, "Trim")
        if kind == "door":
            g.box(fr, uc - 0.06, uc + 0.06, sill, vs + arch_h(ai, k) * 0.8, -dep, -dep + 0.12, "Metal")
            for v in (sill + 0.8, sill + (vs - sill) * 0.55, vs - 0.2):
                for sg in (-1, 1):
                    c = uc + sg * ai * 0.55
                    g.box(fr, c - ai * 0.42, c + ai * 0.42, v, v + 0.16, -dep, -dep + 0.07, "Metal")
        # hood mould and sill
        if kind != "slit" and win.get("hood", True):
            hw = 0.16 + a * 0.08
            g0 = 0.06
            o1, o2 = arch(uc, vs, a + g0, k, ns), arch(uc, vs, a + g0 + hw, k, ns)
            band(g, fr, o1, o2, 0, 0.1 + a * 0.06, "Trim")
            for sg in (-1, 1):
                c = uc + sg * (a + g0 + hw / 2)
                g.box(fr, c - hw * 0.75, c + hw * 0.75, vs - hw * 1.6, vs, 0, 0.16 + a * 0.07, "Trim")
        if kind not in ("slit", "door"):
            g.box(fr, uc - a - 0.2, uc + a + 0.2, sill - 0.32, sill, 0, 0.26, "Trim", dt=0.05)


def course(g, frames, v, size=1.0, mat="Trim"):
    """Moulded string course right round a set of frames [(frame, u0, u1, corner mitre)]."""
    s = size
    prof = [(0, v), (0.14 * s, v + 0.06 * s), (0.30 * s, v + 0.26 * s), (0.30 * s, v + 0.42 * s), (0, v + 0.62 * s)] if g.lod == 0 \
        else [(0, v), (0.30 * s, v + 0.2 * s), (0, v + 0.62 * s)]
    if g.lod == 2 and s < 1.3:
        return
    for fr, u0, u1, m in frames:
        g.prism(fr, prof, u0, u1, mat, caps=m == 0 and not isinstance(fr, Cyl), mitre=m)


def corbels(g, frames, v, out, step=1.15):
    """Corbel table carrying a projecting parapet; v is the top."""
    for fr, u0, u1, m in frames:
        if g.lod == 0:
            n = max(2, round((u1 - u0) / step))
            for i in range(n):
                u = u0 + (u1 - u0) * (i + 0.5) / n
                g.prism(fr, [(0, v - out * 1.9), (out * 0.35, v - out * 1.5), (out * 0.5, v - out * 0.9), (out, v - out * 0.5), (out, v)],
                        u - 0.2, u + 0.2, "Trim")
            g.rect(fr, u0, u1, v - out * 1.9, v, 0.0, "Wall")
        else:
            g.prism(fr, [(0, v - out * 1.5), (out, v)], u0, u1, "Trim", caps=False, mitre=m)


def battlement(g, frames, v, h=1.1, mh=1.05, th=0.5, pitch=1.9, d=0.0):
    """Parapet wall with coped merlons; outer face at distance d."""
    for fr, u0, u1, m in frames:
        a, b = u0 - m * d, u1 + m * d
        g.rect(fr, a, b, v, v + h, d, "Wall")
        g.rect(fr, a, b, v, v + h, d - th, "Wall", back=True)
        k = max(1, ceil((b - a) / fr.seg))
        for i in range(k):
            x, y = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
            g.face(fr, [(x, v + h, d - th), (y, v + h, d - th), (y, v + h, d), (x, v + h, d)], "Trim", (0, 1, 0))
        n = max(2, round((b - a) / pitch))
        if g.lod == 2:
            n = max(2, n // 2)
        w = (b - a) / n
        for i in range(n):
            c = a + w * (i + 0.5)
            g.box(fr, c - w * 0.3, c + w * 0.3, v + h, v + h + mh, d - th, d, "Wall", bottom=False, back=True)
            if g.lod == 0:
                g.prism(fr, [(d - th - 0.08, v + h + mh), (d + 0.1, v + h + mh), (d + 0.1, v + h + mh + 0.12),
                             (d - th / 2, v + h + mh + 0.36), (d - th - 0.08, v + h + mh + 0.12)], c - w * 0.34, c + w * 0.34, "Trim")


def finial(g, c, z, h, mat="Metal", r=0.16):
    n = 6 if g.lod == 0 else 4
    if g.lod == 2:
        g.revolve((c[0], c[1], z), [(r, 0), (0, h)], 4, mat)
        return
    g.revolve((c[0], c[1], z), [(r * 1.3, 0), (r * 0.6, h * 0.2), (r * 1.9, h * 0.3), (r * 0.5, h * 0.4), (r * 1.2, h * 0.5), (r * 0.35, h * 0.58), (0, h)], n, mat)


def pinnacle(g, x, y, z, w, h, n=4):
    """Shafted pinnacle with gablets and a crocketed spirelet."""
    sh = h * 0.42
    ph = pi / 4 if n == 4 else pi / 8
    R = w / 2 / cos(pi / n)
    g.revolve((x, y, z), [(R, 0), (R, sh)], n, "Wall", ph, False)
    g.revolve((x, y, z), [(R * 1.25, sh - 0.02), (R * 1.25, sh + w * 0.14), (R * 0.95, sh + w * 0.22)], n, "Trim", ph, False)
    g.revolve((x, y, z), [(R * 0.95, sh + w * 0.2), (R * 0.12, h * 0.95)], n, "Trim", ph, False)
    if g.lod == 0:
        for i in range(4):
            a = i * pi / 2
            fr = Flat((x + cos(a) * w * 0.5, y + sin(a) * w * 0.5, z + sh), a)
            g.face(fr, [(-w * 0.5, 0, 0.1), (w * 0.5, 0, 0.1), (0, w * 0.95, 0.06)], "Trim", (0, 0, 1))
            g.face(fr, [(-w * 0.5, 0, 0.1), (0, w * 0.95, 0.06), (0, w * 0.95, -w * 0.4)], "Trim", (-1, 0.5, 0))
            g.face(fr, [(w * 0.5, 0, 0.1), (0, w * 0.95, 0.06), (0, w * 0.95, -w * 0.4)], "Trim", (1, 0.5, 0))
        for j in (0.35, 0.6, 0.8):                               # crockets
            rr = R * (0.95 + (0.12 - 0.95) * j)
            zz = z + sh + w * 0.2 + (h * 0.95 - sh - w * 0.2) * j
            for i in range(4):
                a = i * pi / 2 + pi / 4
                g.beam((x + cos(a) * rr * 0.7, y + sin(a) * rr * 0.7, zz), (x + cos(a) * (rr + w * 0.2), y + sin(a) * (rr + w * 0.2), zz + w * 0.16), w * 0.16, "Trim", w * 0.05)
    finial(g, (x, y), z + h * 0.93, h * 0.16, "Trim", w * 0.09)


def buttress(g, fr, u, v0, v1, w, dep, stages=3, pin=0.0):
    """Stepped buttress with sloped weatherings."""
    if g.lod == 2:
        g.box(fr, u - w / 2, u + w / 2, v0, v1, 0, dep * 0.7, "Wall", dt=0.1)
        if pin:
            p = fr.P(u, v1, 0.15)
            g.revolve(p, [(w * 0.7, 0), (0, pin)], 4, "Trim", pi / 4, False)
        return
    H = v1 - v0
    for i in range(stages):
        a, b = v0 + H * (i / stages) ** 0.85, v0 + H * ((i + 1) / stages) ** 0.85
        d1 = dep * (1 - i / stages * 0.62)
        d2 = dep * (1 - (i + 1) / stages * 0.62) if i < stages - 1 else 0.0 if not pin else d1 * 0.7
        ww = w * (1 - i * 0.07)
        sl = min((d1 - d2) * 1.5, (b - a) * 0.6)
        prof = [(d1, a), (d1, b - sl), (d2, b)]
        g.prism(fr, prof, u - ww / 2, u + ww / 2, "Wall", caps=False)
        poly = [(0, a)] + prof + ([(0, b)] if d2 > 0.01 else [])
        for sg in (-1, 1):
            g.face(fr, [(u + sg * ww / 2, v, d) for d, v in poly], "Wall", (sg, 0, 0))
        if g.lod == 0:
            g.prism(fr, [(d1, b - sl - 0.12), (d1 + 0.12, b - sl - 0.06), (d1 + 0.1, b - sl + 0.06), (d1 * 0.5 + d2 * 0.5, b - sl * 0.45)],
                    u - ww / 2 - 0.08, u + ww / 2 + 0.08, "Trim")
    if pin:
        d = dep * (1 - (stages - 1) / stages * 0.62) * 0.35
        g.box(fr, u - w * 0.46, u + w * 0.46, v1, v1 + 0.5, -0.2, d * 2, "Trim")
        x, y, z = fr.P(u, v1 + 0.5, d)
        pinnacle(g, x, y, z, w * 0.8, pin)


def dormer(g, fr, uc, v0, w, h, depth, rnd, roof="Roof", win=True, steep=1.5):
    """Gabled dormer / lucarne: front on the d = 0 plane of fr, running back into the roof."""
    a = w / 2
    rise = a * steep
    if win:
        bay(g, fr, uc - a, uc + a, v0, v0 + h, dict(w=min(w - 0.6, w * 0.62), s=0.35, h=h * 0.5, kind="lancet", lights=2), rnd, "Trim" if w < 2.4 else "Wall")
    else:
        g.rect(fr, uc - a, uc + a, v0, v0 + h, 0, "Wall")
    g.face(fr, [(uc - a, v0 + h, 0), (uc + a, v0 + h, 0), (uc, v0 + h + rise, 0)], "Wall", (0, 0, 1))
    for sg in (-1, 1):
        g.face(fr, [(uc + sg * a, v0, 0), (uc + sg * a, v0 + h, 0), (uc + sg * a, v0 + h, -depth), (uc + sg * a, v0, -depth)], "Wall", (sg, 0, 0))
        e, o = 0.22, 0.28
        L = sqrt((a + e) ** 2 + (rise * (a + e) / a) ** 2)
        low = v0 + h - rise * e / a
        q = [(uc + sg * (a + e), low, o), (uc + sg * (a + e), low, -depth), (uc, v0 + h + rise, -depth - rise * 0.35), (uc, v0 + h + rise, o)]
        t = TILE["Roof"]
        g.face(fr, q, roof, (sg, 0.4, 0), [(0, 0), ((depth + o) / t, 0), ((depth + o) / t, L / t), (0, L / t)] if True else None)
        if g.lod < 2:                                           # coped bargeboard
            g.beam(fr.P(uc + sg * (a + e), low, o), fr.P(uc, v0 + h + rise + 0.05, o), 0.2, "Trim")
    if g.lod < 2:
        x, y, z = fr.P(uc, v0 + h + rise, o)
        finial(g, (x, y), z, w * 0.45, "Metal", 0.08)


def portal(g, fr, uc, v0, w, h, rnd, gabled=True):
    """Projecting entrance porch: three receding orders, double doors, gable with a rose and flanking pinnacles."""
    a = w / 2
    if g.lod == 2:
        g.box(fr, uc - a - 1.2, uc + a + 1.2, v0, v0 + h + a * 2, 0, 1.4, "Wall")
        glass(g, fr, uc, v0, v0 + h, a, arch(uc, v0 + h, a, 1.9, 1), 1.45, "WoodDark")
        return
    ns = 7 if g.lod == 0 else 3
    W, D = a + 2.0, 2.2
    top = v0 + h + arch_h(a + 0.9, 1.9) + 0.6
    P0 = arch(uc, v0 + h, a + 0.9, 1.9, ns)
    for i in range(ns):
        for sg, A, B in ((-1, P0[i], P0[i + 1]), (1, P0[-1 - i], P0[-2 - i])):
            g.face(fr, [(uc + sg * W, A[1], D), (*A, D), (*B, D), (uc + sg * W, B[1], D)], "Wall", (0, 0, 1))
    for sg in (-1, 1):
        x0, x1 = sorted((uc + sg * W, uc + sg * (a + 0.9)))
        g.rect(fr, x0, x1, v0, v0 + h, D, "Wall")
        g.face(fr, [(uc + sg * W, v0, 0), (uc + sg * W, v0, D), (uc + sg * W, top, D), (uc + sg * W, top, 0)], "Wall", (sg, 0, 0))
    g.rect(fr, uc - W, uc + W, P0[ns][1], top, D, "Wall")
    orders = 3 if g.lod == 0 else 1
    for o in range(orders):
        r0, r1 = a + 0.9 - 0.9 * o / orders, a + 0.9 - 0.9 * (o + 1) / orders
        d0, d1 = D - 1.7 * o / orders, D - 1.7 * (o + 1) / orders
        A = [(uc - r0, v0)] + arch(uc, v0 + h, r0, 1.9, ns) + [(uc + r0, v0)]
        B = [(uc - r1, v0)] + arch(uc, v0 + h, r1, 1.9, ns) + [(uc + r1, v0)]
        for i in range(len(A) - 1):
            p, q, r, t = A[i], A[i + 1], B[i + 1], B[i]
            g.face(fr, [(*p, d0), (*q, d0), (*q, d1), (*p, d1)], "Trim", (uc - (p[0] + q[0]) / 2, -0.2 if 0 < i < len(A) - 2 else 0, 0))
            g.face(fr, [(*p, d1), (*q, d1), (*r, d1), (*t, d1)], "Trim", (0, 0, 1))
        if g.lod == 0:                                          # colonnettes
            for sg in (-1, 1):
                x, y, z = fr.P(uc + sg * (r0 - 0.14), v0, d1 + 0.16)
                g.revolve((x, y, z), [(0.2, 0), (0.2, 0.25), (0.12, 0.4), (0.12, h - 0.5), (0.22, h - 0.1), (0.22, h)], 8, "Trim")
    glass(g, fr, uc, v0, v0 + h, a, arch(uc, v0 + h, a, 1.9, ns), D - 1.7, "WoodDark")
    g.box(fr, uc - 0.08, uc + 0.08, v0, v0 + h + a, D - 1.7, D - 1.55, "Metal")
    if gabled:
        ph = W * 1.35
        g.face(fr, [(uc - W, top, D), (uc + W, top, D), (uc, top + ph, D)], "Wall", (0, 0, 1))
        for sg in (-1, 1):
            g.face(fr, [(uc + sg * (W + 0.2), top - 0.2, D + 0.2), (uc + sg * (W + 0.2), top - 0.2, -0.5), (uc, top + ph, -0.5), (uc, top + ph, D + 0.2)], "Roof", (sg, 0.6, 0))
            g.beam(fr.P(uc + sg * (W + 0.2), top - 0.2, D + 0.15), fr.P(uc, top + ph + 0.1, D + 0.15), 0.4, "Trim")
            x, y, z = fr.P(uc + sg * (W + 0.1), v0, D - 0.3)
            pinnacle(g, x, y, z, 1.1, top - v0 + 3.2)
        m = 14
        cr, cv = W * 0.3, top + ph * 0.3
        rg = [(cos(2 * pi * i / m), sin(2 * pi * i / m)) for i in range(m + 1)]
        band(g, fr, [(uc + x * cr * 0.75, cv + y * cr * 0.75) for x, y in rg], [(uc + x * cr, cv + y * cr) for x, y in rg], D, D + 0.2, "Trim")
        g.face(fr, [(uc + x * cr * 0.76, cv + y * cr * 0.76, D + 0.03) for x, y in rg[:-1]], "Window", (0, 0, 1))
        x, y, z = fr.P(uc, top + ph, D)
        finial(g, (x, y), z, 1.8, "Trim", 0.2)
    for i in range(4):
        g.box(fr, uc - W - 0.4 * (3 - i), uc + W + 0.4 * (3 - i), v0 - 0.6 + i * 0.15, v0 - 0.45 + i * 0.15, 0, D + 0.4 * (4 - i), "Flag", bottom=False)


def rose(g, fr, uc, vc, r, dep=0.6):
    """Rose window applied to a gable: moulded ring, glass, radiating tracery."""
    m = 24 if g.lod == 0 else 12
    rg = [(cos(2 * pi * i / m), sin(2 * pi * i / m)) for i in range(m + 1)]
    P = lambda k: [(uc + x * r * k, vc + y * r * k) for x, y in rg]
    g.face(fr, [(*p, 0.06) for p in P(0.9)[:-1]], "Window", (0, 0, 1))
    if g.lod == 2:
        return
    band(g, fr, P(0.88), P(1.08), 0, 0.35, "Trim")
    if g.lod == 0:
        band(g, fr, P(0.30), P(0.38), 0, 0.2, "Trim")
        for i in range(12):
            a = 2 * pi * i / 12
            g.beam(fr.P(uc + cos(a) * r * 0.34, vc + sin(a) * r * 0.34, 0.1), fr.P(uc + cos(a) * r * 0.9, vc + sin(a) * r * 0.9, 0.1), r * 0.05, "Trim")
            b = a + pi / 12
            q, cr = r * 0.72, r * 0.13
            sm = [(uc + cos(b) * q + cos(t * pi / 4) * cr, vc + sin(b) * q + sin(t * pi / 4) * cr) for t in range(9)]
            so = [(uc + cos(b) * q + cos(t * pi / 4) * cr * 1.35, vc + sin(b) * q + sin(t * pi / 4) * cr * 1.35) for t in range(9)]
            band(g, fr, sm, so, 0.05, 0.16, "Trim", sides=False)


# ------------------------------------------------------------------ frames around a tower
def ring_frames(n, r, z, nseg=32):
    """n = 0 round, otherwise n flat faces with inradius r; returns [(frame, u0, u1, mitre)]."""
    if n == 0:
        fr = Cyl((0, 0, z), r, nseg)
        return [(fr, 0.0, 2 * pi * r, 0)]
    t = math.tan(pi / n)
    return [(Flat((r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z), 2 * pi * i / n), -r * t, r * t, t) for i in range(n)]


def stage(g, frames, v0, v1, bays, win, rnd):
    for fr, u0, u1, m in frames:
        w = (u1 - u0) / bays
        for i in range(bays):
            bay(g, fr, u0 + w * i, u0 + w * (i + 1), v0, v1, win, rnd)


def plinth(g, frames, v0, h, out):
    """Battered base running below ground so nothing floats."""
    for fr, u0, u1, m in frames:
        g.prism(fr, [(out * 1.5, v0 - 8), (out, v0 + h * 0.75), (out * 0.9, v0 + h * 0.8), (0, v0 + h)], u0, u1, "Wall", caps=False, mitre=m)
        if g.lod == 0:
            g.prism(fr, [(out, v0 + h * 0.7), (out + 0.14, v0 + h * 0.74), (out + 0.12, v0 + h * 0.84), (out * 0.4, v0 + h * 0.96)], u0, u1, "Trim", caps=False, mitre=m)


def spire(g, n, r, z, h, rnd, lucarnes=1, flare=1.14, ribs=True, crown=True):
    """Steep bell-cast spire with lucarnes; n = 0 round."""
    k = [32, 16, 10][g.lod] if n == 0 else n
    R = r / cos(pi / k) if n else r
    ph = pi / n if n else 0
    prof = [(R * flare, -0.35), (R * flare, 0), (R * 1.0, h * 0.07), (R * 0.86, h * 0.16)]
    m = 5 if g.lod == 0 else 2
    for i in range(1, m + 1):
        prof.append((R * 0.86 * (1 - i / m) + 0.1 * (i == m), h * (0.16 + 0.84 * i / m)))
    g.revolve((0, 0, z), prof, k, "Roof", ph, n == 0)
    if g.lod == 0:
        g.revolve((0, 0, z), [(R * flare - 0.9, -0.36), (R * flare + 0.06, -0.36), (R * flare + 0.06, -0.12)], k, "WoodDark", ph, n == 0)
        for q in (0.42, 0.74):                                   # lead bands
            rr = R * 0.86 * (1 - (q - 0.16) / 0.84)
            g.revolve((0, 0, z + h * q), [(rr + 0.02, -0.2), (rr + 0.12, -0.1), (rr + 0.1, 0.1), (rr - 0.05, 0.22)], k, "Metal", ph, n == 0)
        if n and ribs:
            for i in range(n):
                a = ph + 2 * pi * i / n
                for (r0, z0), (r1, z1) in zip(prof[1:-1], prof[2:]):
                    g.beam((r0 * cos(a), r0 * sin(a), z + z0), (r1 * cos(a), r1 * sin(a), z + z1), 0.22, "Metal")
    if g.lod < 2:
        for lv in range(lucarnes):
            q = 0.12 + 0.24 * lv
            rr = r * 0.86 * (1 - max(0, q - 0.16) / 0.84) * 1.02
            lw = min(2.2, r * (0.42 - 0.1 * lv)) + 0.35
            for i in range(4):
                a = i * pi / 2 + (pi / 4 if lv % 2 else 0)
                fr = Flat((cos(a) * rr, sin(a) * rr, z + h * q), a)
                dormer(g, fr, 0, 0, lw, lw * 1.25, r * 0.5, rnd, steep=1.9)
    finial(g, (0, 0), z + h - 0.3, 2.2 + r * 0.22, "Metal", 0.13 + r * 0.012)


def shifted(fn, g, x, y, z=0.0):
    """Run fn(g) and translate what it added."""
    i = len(g.v)
    fn()
    g.v[i:] = [(p[0] + x, p[1] + y, p[2] + z) for p in g.v[i:]]


def bartizan(g, x, y, z, r, h, rh, rnd, n=0):
    """Corbelled corner turret with its own spire."""
    def f():
        k = [14, 8, 6][g.lod]
        g.revolve((0, 0, z), [(0.15, -r * 2.6), (r * 0.45, -r * 1.9), (r * 0.5, -r * 1.75), (r * 0.8, -r * 0.9), (r * 0.85, -r * 0.75), (r * 1.08, -0.1), (r * 1.08, 0.15), (r, 0.3)], k, "Trim")
        fr = ring_frames(n, r, z, k)
        stage(g, fr, 0.2, h, 5 if n == 0 else 1, dict(w=r * 0.42, s=h * 0.3, h=h * 0.3, kind="slit" if r < 1.4 else "lancet", hood=False), rnd)
        course(g, fr, h - 0.35, 0.8)
        spire(g, n, r, z + h + 0.2, rh, rnd, 0, 1.22)
    shifted(f, g, x, y)


# ------------------------------------------------------------------ towers
def tower(g, b, rnd):
    """Round / octagonal / square tower. Options: n faces, top gallery|crown|belfry, stair, bart, lucarnes."""
    sq = b["type"] == "stower"
    n = b.get("n", 4 if sq else 0)
    r = b["w"] / 2 if sq else b["r"]
    H, RH = b["h"], b["roofH"]
    top = b.get("top", "gallery")
    nseg = [40 if r > 8 else 28 if r > 4 else 18, 18, 10][g.lod]
    F = ring_frames(n, r, 0, nseg)
    plinth(g, F, 0, 2.4 if r > 4 else 1.4, 0.55 if r > 4 else 0.3)
    crownh = {"gallery": 5.2, "belfry": min(13.0, H * 0.26), "crown": 5.0}[top] if r > 4 else 0.0
    body = H - crownh
    # storeys grow lighter and more open with height
    z, i = 2.4 if r > 4 else 1.4, 0
    circ = 2 * pi * r if n == 0 else 2 * r * math.tan(pi / n)
    nst = max(2, round((body - z) / (7.2 if r > 6 else 5.6)))
    hs = (body - z) / nst
    for i in range(nst):
        q = i / max(1, nst - 1)
        if n == 0:
            bays = max(5, round(circ / (4.6 if r > 6 else 3.2)))
        else:
            bays = max(1, round(circ / (4.4 if r > 6 else 3.6)))
        if q < 0.2:
            win = dict(w=0.5, s=hs * 0.35, h=1.7, kind="slit") if r > 2.6 else None
        elif q > 0.75 and r > 5:
            win = dict(w=min(1.9, circ / bays * 0.5), s=hs * 0.16, h=hs * 0.46, kind="tracery")
        elif r > 3.2:
            win = dict(w=1.15 + 0.25 * (i % 2), s=hs * 0.26, h=hs * 0.34, kind="lancet")
        else:
            win = dict(w=0.6, s=hs * 0.3, h=hs * 0.3, kind="lancet" if i % 2 else "slit", hood=False)
        stage(g, F, z + hs * i, z + hs * (i + 1), bays, win, rnd)
        course(g, F, z + hs * (i + 1) - 0.4, 1.0 if r > 4 else 0.7)
        if g.lod == 0 and r > 5 and i == nst - 2:                # blind arcade under the upper storey
            for fr, u0, u1, m in F:
                k = max(3, round((u1 - u0) / 1.25))
                w = (u1 - u0) / k
                for j in range(k):
                    c, v = u0 + w * (j + 0.5), z + hs * (i + 1) - 2.3
                    band(g, fr, arch(c, v, w * 0.36, 1.7, 3), arch(c, v, w * 0.5, 1.7, 3), 0, 0.16, "Trim")
                    g.box(fr, c - w * 0.5 - 0.07, c - w * 0.5 + 0.07, v - 0.9, v, 0, 0.16, "Trim")
    # corner / pilaster buttresses
    if n:
        for j in range(n):
            fr, u0, u1, m = F[j]
            if n == 4:
                for sg in (-1, 1):
                    buttress(g, fr, sg * (u1 - 0.85), 0, body * 0.9, 1.5, 1.7 if r > 5 else 1.0, 4)
            else:
                a = 2 * pi * (j + 0.5) / n
                R = r / cos(pi / n)
                buttress(g, Flat((R * cos(a) * 0.985, R * sin(a) * 0.985, 0), a), 0, 0, body * 0.94, 1.0, 1.0, 4)
    elif r > 6:
        for j in range(8 if r > 9 else 6):
            a = 2 * pi * (j + 0.25) / (8 if r > 9 else 6)
            buttress(g, Flat((r * cos(a) * 0.995, r * sin(a) * 0.995, 0), a), 0, 0, body * 0.46, 1.5, 1.9, 3)
    z = body
    if r <= 4:                                                  # slender turret straight into its spire
        course(g, F, z - 0.2, 1.2)
        spire(g, n, r, z + 0.5, RH, rnd, 0, 1.2)
        return
    out = 0.95
    if top in ("gallery", "crown"):
        corbels(g, F, z, out)
        F2 = ring_frames(n, r + out, 0, nseg)
        course(g, F2, z - 0.1, 0.9)
        if top == "gallery":                                     # glazed machicolated gallery below the eaves
            bn = max(8, round(2 * pi * (r + out) / 2.7)) if n == 0 else max(2, round(2 * (r + out) * math.tan(pi / n) / 2.7))
            stage(g, F2, z + 0.4, z + 5.0, bn, dict(w=1.35, s=0.7, h=2.0, kind="lancet"), rnd)
            course(g, F2, z + 4.75, 1.1)
            zr = z + 5.4
            rr = r + out
        else:                                                    # battlemented wall walk with the spire set back
            battlement(g, F2, z + 0.4, 1.2, 1.1)
            if n == 0:
                g.revolve((0, 0, z + 0.5), [(r + out, 0), (0.01, 0.05)], nseg, "Flag")
            else:
                g.revolve((0, 0, z + 0.5), [((r + out) / cos(pi / n), 0), (0.01, 0.05)], n, "Flag", pi / n, False)
            rr = r * 0.8
            F3 = ring_frames(n, rr, 0, nseg)
            bn = max(6, round(2 * pi * rr / 3)) if n == 0 else max(1, round(2 * rr * math.tan(pi / n) / 3))
            stage(g, F3, z + 0.4, z + 4.6, bn, dict(w=1.2, s=0.9, h=1.5, kind="lancet"), rnd)
            course(g, F3, z + 4.3, 1.0)
            zr = z + 4.9
    else:                                                        # tall open-louvred belfry
        bn = 8 if n == 0 else max(2 if n == 4 else 1, round(circ / 4.2))
        stage(g, F, z + 0.2, H - 0.9, bn, dict(w=min(2.3, (circ / bn) * 0.6), s=1.2, h=crownh * 0.48, kind="louvre", dep=0.9), rnd)
        corbels(g, F, H - 0.5, 0.6, 0.9)
        F2 = ring_frames(n, r + 0.6, 0, nseg)
        battlement(g, F2, H - 0.5, 0.9, 0.9, 0.45, 1.7)
        zr = H + 0.1
        rr = r * 0.93
        if n == 0:
            g.revolve((0, 0, H), [(r + 0.5, 0), (0.01, 0.05)], nseg, "Flag")
        else:
            g.revolve((0, 0, H), [((r + 0.5) / cos(pi / n), 0), (0.01, 0.05)], n, "Flag", pi / n, False)
    # spire
    sn = {0: 0, 4: 8, 8: 8}.get(n, n)
    if n == 4 and b.get("roof") == "pyramid":
        sn = 4
    spire(g, sn, rr * (0.99 if sn != 8 or n == 8 else 0.97), zr, RH, rnd, b.get("lucarnes", 2), 1.1 if top == "gallery" else 1.04)
    if n == 4 and sn == 8 and top == "gallery":                  # flat corners behind the octagon
        g.revolve((0, 0, zr - 0.3), [(rr / cos(pi / 4) + 0.1, 0), (0.01, 0.3)], 4, "Flag", pi / 4, False)
    # corner pinnacles / bartizans
    if n == 4:
        for j in range(4):
            a = pi / 4 + j * pi / 2
            R = (r + (out if top != "belfry" else 0.5)) * sqrt(2) - 0.5
            x, y = R * cos(a), R * sin(a)
            if b.get("bart"):
                bartizan(g, x, y, body + (1.5 if top == "belfry" else 0), 1.75 if r > 7 else 1.35, crownh + 2.2, RH * 0.36, rnd)
            else:
                pinnacle(g, x, y, zr - 1.2, 1.6 if r > 7 else 1.2, 8.5 if r > 7 else 6.5)
    for ang, hh, rr2 in b.get("stairs", []):                     # attached stair turrets
        a = math.radians(ang)
        R = r + rr2 * 0.45

        def f():
            fr = ring_frames(8, rr2, 0)
            plinth(g, fr, 0, 1.8, 0.3)
            k = max(2, round(hh / 6))
            for i in range(k):
                stage(g, fr, 1.8 + (hh - 1.8) * i / k, 1.8 + (hh - 1.8) * (i + 1) / k, 1, dict(w=0.5, s=1.5 + i % 2, h=1.5, kind="slit"), rnd)
                course(g, fr, 1.8 + (hh - 1.8) * (i + 1) / k - 0.3, 0.8)
            battlement(g, ring_frames(8, rr2 + 0.25, 0), hh, 0.5, 0.6, 0.35, 1.3)
            spire(g, 8, rr2 * 0.92, hh + 0.4, rr2 * 5.2, rnd, 0, 1.0)
        shifted(f, g, R * cos(a), R * sin(a))
    for ang, zz, rb, hb, rhb in b.get("hung", []):               # turrets corbelled off the shaft
        a = math.radians(ang)
        bartizan(g, (r + rb * 0.35) * cos(a), (r + rb * 0.35) * sin(a), zz, rb, hb, rhb, rnd)
    if b.get("clock"):
        zc = body - 5.2 if top != "gallery" else body - 4.2
        for j in range(4):
            fr = F[j][0]
            cr = min(r * 0.52, 3.6)
            m = 28 if g.lod == 0 else 14
            rg = [(cos(2 * pi * i / m), sin(2 * pi * i / m)) for i in range(m + 1)]
            g.box(fr, -cr * 1.35, cr * 1.35, zc - cr * 1.35, zc + cr * 1.35, 0, 0.35, "Trim")
            g.face(fr, [(x * cr, zc + y * cr, 0.42) for x, y in rg[:-1]], "Clock", (0, 0, 1), [(0.5 + x * 0.5, 0.5 + y * 0.5) for x, y in rg[:-1]])
            if g.lod < 2:
                band(g, fr, [(x * cr, zc + y * cr) for x, y in rg], [(x * cr * 1.14, zc + y * cr * 1.14) for x, y in rg], 0.35, 0.7, "Trim")
    if b.get("door"):
        fr = F[b["door"] - 1][0]
        portal(g, fr, 0, 0.2, 3.6, 4.2, rnd)


# ------------------------------------------------------------------ wings
def wing(g, b, rnd):
    """Range with traceried storeys, buttresses, gabled slate roof, dormers, chimneys and dressed gable ends."""
    W, D, H = b["w"], b["d"], b["h"]
    along_x = W >= D
    L, B = (W, D) if along_x else (D, W)
    rot = 0.0 if along_x else pi / 2
    side = [(Flat((0, 0, 0), 0), 0)] * 0
    fr_s = []
    for a, dist, ln in ((-pi / 2 + rot, B / 2, L), (pi / 2 + rot, B / 2, L), (rot, L / 2, B), (pi + rot, L / 2, B)):
        fr_s.append((Flat((cos(a) * dist, sin(a) * dist, 0), a), -ln / 2, ln / 2, 1))
    style = b.get("style", "range")
    plinth(g, fr_s, 0, 2.0, 0.5)
    nb = max(2, round(L / b.get("bay", 5.2)))
    ne = max(1, round(B / 6.0))
    z = 2.0
    if style == "hall":                                          # one monumental storey over a low undercroft
        st = [(z, z + 3.6, dict(w=0.55, s=0.9, h=1.2, kind="slit")),
              (z + 3.6, H, dict(w=L / nb * 0.56, s=1.0, h=(H - z - 3.6) * 0.5, kind="tracery", dep=1.0))]
    else:
        ns = max(2, round((H - z) / b.get("storey", 6.2)))
        hs = (H - z) / ns
        kinds = [dict(w=1.15, s=hs * 0.3, h=hs * 0.28, kind="lancet"), dict(w=1.9, s=hs * 0.2, h=hs * 0.4, kind="tracery"),
                 dict(w=1.4, s=hs * 0.24, h=hs * 0.38, kind="lancet")]
        st = [(z + hs * i, z + hs * (i + 1), kinds[min(i, 1) if ns < 3 else (0 if i == 0 else 1 if i == ns - 1 else 2)]) for i in range(ns)]
    for idx, (fr, u0, u1, m) in enumerate(fr_s):
        k = nb if idx < 2 else ne
        for v0, v1, wn in st:
            if idx >= 2 and style == "hall" and wn["kind"] == "tracery":
                bay(g, fr, u0, u1, v0, v1, dict(w=B * 0.42, s=1.0, h=(v1 - v0) * 0.36, kind="tracery", dep=1.0, lights=4), rnd)
            else:
                stage(g, [(fr, u0, u1, m)], v0, v1, k, wn, rnd)
    for v0, v1, _ in st[1:]:
        course(g, fr_s, v0 - 0.3, 0.9)
    # buttresses between the bays
    bd = b.get("butt", 1.1 if style != "hall" else 2.2)
    bw = 1.0 if style != "hall" else 1.5
    for idx in range(2):
        fr, u0, u1, m = fr_s[idx]
        for i in range(nb + 1):
            u = min(max(u0 + (u1 - u0) * i / nb, u0 + bw / 2), u1 - bw / 2)
            buttress(g, fr, u, 0, H - (0.6 if style == "hall" else 1.4), bw, bd, 3, 4.6 if style == "hall" else (3.4 if b.get("pins") else 0))
    if b.get("flying") and g.lod < 2:                            # flyers from outer piers to the clerestory
        for idx in range(2):
            fr, u0, u1, m = fr_s[idx]
            for i in range(nb + 1):
                u = min(max(u0 + (u1 - u0) * i / nb, u0 + 0.8), u1 - 0.8)
                o = 6.2
                g.box(fr, u - 0.75, u + 0.75, -6, H * 0.56, o, o + 1.9, "Wall", back=True)
                x, y, zz = fr.P(u, H * 0.56, o + 0.95)
                pinnacle(g, x, y, zz, 1.5, 7.0)
                n = 6 if g.lod == 0 else 3
                low = [(o * (1 - t / n), H * 0.36 + (H * 0.30) * sin(t / n * pi / 2)) for t in range(n + 1)]
                for (d0, a0), (d1, a1), t in zip(low[:-1], low[1:], range(n)):
                    t0, t1 = H * 0.52 + (H * 0.30) * (t / n), H * 0.52 + (H * 0.30) * ((t + 1) / n)
                    for sg in (-1, 1):
                        g.face(fr, [(u + sg * 0.4, a0, d0), (u + sg * 0.4, t0, d0), (u + sg * 0.4, t1, d1), (u + sg * 0.4, a1, d1)], "Wall", (sg, 0, 0))
                    g.face(fr, [(u - 0.4, a0, d0), (u + 0.4, a0, d0), (u + 0.4, a1, d1), (u - 0.4, a1, d1)], "Trim", (0, -1, 0))
                    g.face(fr, [(u - 0.4, t0, d0), (u + 0.4, t0, d0), (u + 0.4, t1, d1), (u - 0.4, t1, d1)], "Trim", (0, 1, 0))
    roof = b.get("roof", "gable")
    if roof == "crenel":
        corbels(g, fr_s, H, 0.7)
        F2 = [(Flat((f.o[0] + f.n[0] * 0.7, f.o[1] + f.n[1] * 0.7, 0), math.atan2(f.n[1], f.n[0])), u0 - 0.7, u1 + 0.7, 1) for f, u0, u1, m in fr_s]
        battlement(g, F2, H, 1.2, 1.1)
        g.raw([(x, y, H + 0.1) for x, y in ((-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2))], [(0, 0, 1)] * 4,
              [(x / 6, y / 6) for x, y in ((-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2))], "Flag")
    else:
        corbels(g, fr_s[:2], H, 0.45, 0.95)
        pitch = math.radians(b.get("roofPitch", 54))
        e = 0.6
        rise = B / 2 * math.tan(pitch)
        hip = roof == "hip"
        T = (cos(rot), sin(rot), 0)
        for sg in (-1, 1):
            S = (-sin(rot) * sg, cos(rot) * sg, 0)               # horizontal outward
            w_ = (-S[0] * cos(pitch), -S[1] * cos(pitch), sin(pitch))
            nn = (S[0] * sin(pitch), S[1] * sin(pitch), cos(pitch))
            t = tuple(x * (-sg) for x in T)                      # right-handed: t x w = n
            fr = Basis((S[0] * B / 2, S[1] * B / 2, H), t, w_, nn)
            sl = B / 2 / cos(pitch)
            x0, hx = L / 2 - (0.35 if not hip else -e), (rise * 0.75 if hip else 0)
            nseg_ = max(1, round(L / 8)) if not hip and g.lod == 0 else 1
            P = lambda u, v: (u, v, 0.12 + (0.06 * sin(u * 0.7 + v) if g.lod == 0 and not hip and -0.5 < v < sl - .1 else 0))
            for i in range(nseg_):                               # gentle sag keeps long roofs from looking ruled
                ua, ub = -x0 + 2 * x0 * i / nseg_, -x0 + 2 * x0 * (i + 1) / nseg_
                if hip:
                    g.face(fr, [P(ua, -e), P(ub, -e), P(ub - hx - e, sl), P(ua + hx + e, sl)], "Roof", (0, 0, 1))
                else:
                    g.face(fr, [P(ua, -e), P(ub, -e), P(ub, sl / 2), P(ua, sl / 2)], "Roof", (0, 0, 1))
                    g.face(fr, [P(ua, sl / 2), P(ub, sl / 2), P(ub, sl), P(ua, sl)], "Roof", (0, 0, 1))
            g.prism(fr, [(-0.3, -e), (0.14, -e), (0.14, -e + 0.18)], -x0, x0, "Metal")
        if hip:
            for sg in (-1, 1):
                run = rise * 0.75
                a0 = rot + (0 if sg > 0 else pi)
                fr = Flat((cos(a0) * L / 2, sin(a0) * L / 2, H), a0)
                g.face(fr, [(-B / 2 - e, -0.6, e), (B / 2 + e, -0.6, e), (0, rise + 0.1, -run)], "Roof", (0, 0.5, 1))
        # ridge with cresting
        rl = L / 2 - (rise * 0.75 if hip else 0.5)
        p0, p1 = (-T[0] * rl, -T[1] * rl, H + rise + 0.2), (T[0] * rl, T[1] * rl, H + rise + 0.2)
        g.beam(p0, p1, 0.34, "Metal")
        if g.lod == 0:
            n = int(2 * rl / 1.5)
            for i in range(n):
                u = -rl + 2 * rl * (i + 0.5) / n
                g.revolve((T[0] * u, T[1] * u, H + rise + 0.3), [(0.13, 0), (0.05, 0.4), (0.12, 0.5), (0, 0.85)], 4, "Metal")
        # gable ends
        if not hip:
            for idx in (2, 3):
                fr, u0, u1, m = fr_s[idx]
                g.face(fr, [(u0, H, 0), (u1, H, 0), (0, H + rise, 0)], "Wall", (0, 0, 1))
                g.face(fr, [(u0, H, -0.7), (u1, H, -0.7), (0, H + rise + .6, -0.7)], "Wall", (0, 0, -1))
                if B > 12:
                    rose(g, fr, 0, H + rise * 0.34, min(B * 0.15, rise * 0.24))
                elif g.lod < 2:
                    dormer_w = dict(w=1.3, s=0.2, h=rise * 0.2, kind="lancet")
                    pts = arch(0, H + rise * 0.36, 0.65, 1.9, 4)
                    glass(g, fr, 0, H + rise * 0.14, H + rise * 0.36, 0.65, pts, 0.06, "Window")
                    band(g, fr, [(-0.65, H + rise * 0.14)] + pts + [(0.65, H + rise * 0.14)],
                         [(-0.9, H + rise * 0.14)] + arch(0, H + rise * 0.36, 0.9, 1.9, 4) + [(0.9, H + rise * 0.14)], 0, 0.25, "Trim")
                if b.get("crow"):                                # crow-stepped gable
                    n = max(4, int(B / 1.5))
                    if g.lod == 2:
                        n = 4
                    for i in range(n):
                        for sg in (-1, 1):
                            ua, ub = sorted((sg * B / 2 * (1 - i / n), sg * B / 2 * (1 - (i + 1) / n)))
                            va = H + rise * i / n
                            g.box(fr, ua, ub, va - 0.2, H + rise * (i + 1) / n + 0.75, -0.75, 0.1, "Wall", bottom=False, back=True)
                            g.box(fr, ua - 0.06, ub + 0.06, H + rise * (i + 1) / n + 0.75, H + rise * (i + 1) / n + 0.93, -0.83, 0.2, "Trim", back=True)
                else:
                    for sg in (-1, 1):
                        g.beam(fr.P(sg * (B / 2 + 0.45), H - 0.25, -0.3), fr.P(0, H + rise + 0.5, -0.3), 0.85, "Trim")
                for sg in (-1, 1):
                    x, y, zz = fr.P(sg * (B / 2 - 0.1), H - 0.8, -0.2)
                    pinnacle(g, x, y, zz, 1.25, 6.4 if B > 12 else 5.2)
                x, y, zz = fr.P(0, H + rise + (0.9 if b.get("crow") else 0.6), -0.3)
                finial(g, (x, y), zz, 2.4, "Trim", 0.2)
        # dormers in two sizes, alternating
        if not b.get("nodormer"):
            for idx in range(2):
                fr, u0, u1, m = fr_s[idx]
                for i in range(nb):
                    if (i + idx) % 2 and style != "hall" and nb > 4 and not b.get("alldormer"):
                        continue
                    u = u0 + (u1 - u0) * (i + 0.5) / nb
                    back = 0.6
                    f2 = Flat(fr.P(0, 0, -back), math.atan2(fr.n[1], fr.n[0]))
                    dw = 2.5 if B > 12 else 2.1
                    if g.lod < 2:
                        dormer(g, f2, u, H + 0.3, dw, 2.4, 3.4, rnd, steep=1.7)
                    else:
                        g.box(f2, u - dw / 2, u + dw / 2, H, H + 3.6, -3, 0, "Wall")
                    if B > 15 and g.lod < 2 and (i % 2 == 0):    # upper row of small vents
                        up = rise * 0.52
                        f3 = Flat(fr.P(0, 0, -up / math.tan(pitch)), math.atan2(fr.n[1], fr.n[0]))
                        dormer(g, f3, u + L / nb / 2 if i < nb - 1 else u, H + up - 0.2, 1.4, 1.2, 1.6, rnd, steep=1.8)
        # chimney stacks
        if not b.get("nochimney"):
            nc = max(1, round(L / 22))
            for i in range(nc):
                u = -L / 2 + L * (i + 0.5) / nc + 2.6
                off = B * 0.17 * (1 if i % 2 else -1)
                x, y = T[0] * u - sin(rot) * off, T[1] * u + cos(rot) * off
                base = H + rise - abs(off) * math.tan(pitch) - 1.5
                htop = rise - (base - H) + 3.4
                for (wx, wy) in ((1.15, 0.65),):
                    f4 = [(Flat((x + cos(a) * d, y + sin(a) * d, base), a), -hw, hw, 1) for a, d, hw in
                          ((rot, wx, wy), (rot + pi / 2, wy, wx), (rot + pi, wx, wy), (rot - pi / 2, wy, wx))]
                    for fr, u0, u1, m in f4:
                        g.rect(fr, u0, u1, 0, htop, 0, "Wall")
                    course(g, f4, htop - 0.7, 0.8)
                    g.raw([(x - 1.2, y - 1.2, base + htop), (x + 1.2, y - 1.2, base + htop), (x + 1.2, y + 1.2, base + htop), (x - 1.2, y + 1.2, base + htop)][0:0] or
                          [f4[0][0].P(-wy, htop, 0), f4[0][0].P(wy, htop, 0), f4[2][0].P(-wy, htop, 0), f4[2][0].P(wy, htop, 0)], [(0, 0, 1)] * 4, [(0, 0), (1, 0), (1, 1), (0, 1)], "Trim")
                if g.lod == 0:
                    for q in (-0.7, 0, 0.7):
                        g.revolve((x + T[0] * q, y + T[1] * q, base + htop), [(0.28, 0), (0.22, 0.9), (0.3, 1.0), (0.3, 1.15), (0.2, 1.15), (0.2, 0.6)], 8, "Trim")
        # fleche on the ridge of great roofs
        if b.get("fleche"):
            u = b["fleche"] * L

            def f():
                zz = H + rise - 1.2
                F = ring_frames(8, 1.5, zz)
                stage(g, F, 0, 5.2, 1, dict(w=0.75, s=1.6, h=2.0, kind="louvre", dep=0.3, hood=False), rnd)
                course(g, F, 4.9, 0.7)
                spire(g, 8, 1.5, zz + 5.5, 13.5, rnd, 0, 1.15)
            shifted(f, g, T[0] * u, T[1] * u)
    if b.get("oriel") is not None and g.lod < 2:                 # corbelled oriel bay
        fr = fr_s[b["oriel"]][0]
        x, y, _ = fr.P(0, 0, 0.6)
        bartizan(g, x, y, H * 0.42, 2.4, H * 0.5, 7.5, rnd, 8)
    if b.get("gate"):
        for idx in range(2):
            portal(g, fr_s[idx][0], 0, 0.1, 5.4, 5.2, rnd)
    for idx, uf in b.get("portals", []):
        fr, u0, u1, m = fr_s[idx]
        portal(g, fr, uf * u1, 0.2, 3.2, 3.8, rnd)


# ------------------------------------------------------------------ curtain wall, courts, bridges, boathouse
def arcade_bays(g, fr, u0, u1, n, h, th, top, mat="Wall", pier=0.9, k=1.7):
    """Open pointed arcade: piers with capitals, arches through the full thickness th (d from -th to 0)."""
    w = (u1 - u0) / n
    ns = [6, 3, 1][g.lod]
    a = w / 2 - pier / 2
    vs = h - arch_h(a, k)
    for i in range(n + 1):
        u = u0 + w * i
        ua, ub = max(u0, u - pier / 2), min(u1, u + pier / 2)
        g.box(fr, ua, ub, -0.4, vs, -th, 0, mat, back=True)
        if g.lod == 0:
            g.box(fr, ua - 0.1, ub + 0.1, vs - 0.35, vs, -th - 0.1, 0.1, "Trim", back=True)
            g.box(fr, ua - 0.12, ub + 0.12, -0.4, 0.5, -th - 0.12, 0.12, "Trim", back=True)
    for i in range(n):
        uc = u0 + w * (i + 0.5)
        P = arch(uc, vs, a, k, ns)
        for d, nd in ((0, 1), (-th, -1)):
            for j in range(ns):
                for sg, A, B in ((-1, P[j], P[j + 1]), (1, P[-1 - j], P[-2 - j])):
                    e = uc + sg * w / 2
                    g.face(fr, [(e, A[1], d), (*A, d), (*B, d), (e, B[1], d)], mat, (0, 0, nd))
            g.rect(fr, uc - w / 2, uc + w / 2, P[ns][1], top, d, mat, back=nd < 0)
        for p, q in zip(P[:-1], P[1:]):
            g.face(fr, [(*p, 0), (*q, 0), (*q, -th), (*p, -th)], "Trim", (uc - (p[0] + q[0]) / 2, -1, 0))
        if g.lod == 0:
            band(g, fr, P, arch(uc, vs, a + 0.28, k, ns), 0, 0.14, "Trim")


def court(g, b, rnd):
    W, D = b["w"], b["d"]
    q = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2)]
    g.raw([(x, y, 0.06) for x, y in q], [(0, 0, 1)] * 4, [(x / 6, y / 6) for x, y in q], "Flag")
    if b.get("arcade"):
        dep = 4.2
        for a, dist, ln in ((-pi / 2, D / 2, W), (pi / 2, D / 2, W), (0, W / 2, D), (pi, W / 2, D)):
            fr = Flat((cos(a) * (dist - dep), sin(a) * (dist - dep), 0.06), a + pi)      # faces the garth
            hl = ln / 2 - dep
            n = max(4, round(2 * hl / 3.6))
            arcade_bays(g, fr, -hl, hl, n, 4.3, 0.7, 5.2)
            course(g, [(fr, -hl, hl, -1)], 4.9, 0.8)
            for i in range(0, n + 1):
                if g.lod < 2:
                    buttress(g, fr, -hl + 2 * hl * i / n, -0.2, 5.0, 0.6, 0.6, 2, 2.2)
            g.face(fr, [(-hl, 5.3, 0.4), (hl, 5.3, 0.4), (hl + dep, 7.6, -dep), (-hl - dep, 7.6, -dep)], "Roof", (0, 1, 0.4))
            g.face(fr, [(-hl, 5.2, 0.3), (hl, 5.2, 0.3), (hl + dep, 7.5, -dep), (-hl - dep, 7.5, -dep)], "WoodDark", (0, -1, -0.4))
    s = min(W, D) / 2 - (4.2 if b.get("arcade") else 3)
    if s > 6:                                                   # quartered lawns round the centrepiece
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, x1, y0, y1 = sx * 3.6, sx * (s - 1.5), sy * 3.6, sy * (s - 1.5)
                P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                if sx * sy < 0:
                    P = P[::-1]
                g.raw([(x, y, 0.22) for x, y in P], [(0, 0, 1)] * 4, [(x / 6, y / 6) for x, y in P], "Grass")
                for (ax, ay), (bx, by) in zip(P, P[1:] + P[:1]):
                    g.beam((ax, ay, 0.16), (bx, by, 0.16), 0.36, "Trim")
    n = [20, 12, 8][g.lod]
    if b.get("fountain"):
        g.revolve((0, 0, 0), [(3.3, 0), (3.3, 0.25), (2.9, 0.35), (2.9, 0.85), (3.05, 1.0), (2.6, 1.0), (2.5, 0.6), (0.6, 0.55), (0.5, 1.6), (0.35, 2.0), (0.4, 2.5),
                              (1.5, 2.95), (1.55, 3.1), (1.35, 3.05), (0.3, 2.8), (0.25, 3.9), (0.7, 4.2), (0.7, 4.3), (0.15, 4.2), (0.12, 4.9), (0, 5.4)], n, "Trim")
    elif b.get("arcade"):
        g.revolve((0, 0, 0), [(1.9, 0), (1.9, 0.3), (1.4, 0.4), (1.35, 1.1), (1.5, 1.2), (1.1, 1.2), (1.05, 0.3)], n, "Trim")


def curtain(g, b, rnd):
    """Battlemented curtain wall with a corbelled walk and drum towers at the angles."""
    pts, H = b["points"], b["h"]
    cx = sum(p[0] for p in pts) / len(pts)
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        a = math.atan2(dy, dx) - pi / 2                          # outward = right of travel (lake side)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        fr = Flat((mx, my, 0), a)
        F = [(fr, -L / 2, L / 2, 0)]
        n = max(2, round(L / 6.5))
        g.prism(fr, [(1.9, -10), (1.2, 1.5), (1.0, 2.2)], -L / 2, L / 2, "Wall", caps=False)
        f1 = Flat((mx + fr.n[0], my + fr.n[1], 0), a)
        stage(g, [(f1, -L / 2, L / 2, 0)], 2.2, H, n, dict(w=0.5, s=2.2, h=1.7, kind="slit"), rnd)
        g.rect(fr, -L / 2, L / 2, -2, H, -1.0, "Wall", back=True)
        for i in range(n + 1):
            buttress(g, f1, min(max(-L / 2 + L * i / n, -L / 2 + 0.6), L / 2 - 0.6), -6, H - 2.2, 1.3, 1.5, 3)
        corbels(g, [(f1, -L / 2, L / 2, 0)], H, 0.6, 1.1)
        g.face(fr, [(-L / 2, H + 0.1, -1.0), (L / 2, H + 0.1, -1.0), (L / 2, H + 0.1, 1.6), (-L / 2, H + 0.1, 1.6)], "Flag", (0, 1, 0))
        battlement(g, [(f1, -L / 2, L / 2, 0)], H, 1.1, 1.05, 0.5, 1.9, 0.6)
    for i, (x, y) in enumerate(pts[1:-1]):
        shifted(lambda: tower(g, dict(type="rtower", r=4.6, h=H + 9, roofH=13, top="crown", lucarnes=1), rnd), g, x, y)


def bridge(g, b, rnd, gh):
    """Stone viaduct on tall pointed arches, or a timber covered bridge on stone piers. gh(x, y) = ground height."""
    (x0, y0, z0), (x1, y1, z1) = b["from"], b["to"]
    L = math.hypot(x1 - x0, y1 - y0)
    a = math.atan2(y1 - y0, x1 - x0) - pi / 2
    mx, my, mz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    fr = Flat((0, 0, 0), a, (z1 - z0) / L)
    W = b["width"]
    cov = b["type"] == "covered"
    n = max(3, round(L / (15.0 if cov else 13.5)))
    w, pw = L / n, 3.0
    ns = [9, 5, 2][g.lod]
    th = 1.5
    gz = lambda u: gh(mx + u * fr.t[0], my + u * fr.t[1]) - mz - u * fr.slope
    hw = W / 2
    for i in range(n + 1):
        u = -L / 2 + w * i
        base = min(gz(max(-L / 2, u - 2)), gz(min(L / 2, u + 2)), gz(min(max(u, -L / 2), L / 2))) - 3
        ua, ub = max(-L / 2, u - pw / 2), min(L / 2, u + pw / 2)
        if base < -th:
            for j, (grow, f0, f1) in enumerate(((0.9, 0, 0.35), (0.45, 0.35, 0.7), (0.0, 0.7, 1))):
                vt = -th - (0 if cov else 0.0)
                va, vb = base + (vt - base) * f0, base + (vt - base) * f1
                g.box(fr, ua - grow * 0.5, ub + grow * 0.5, va, vb, -hw - grow, hw + grow, "Wall", bottom=False, back=True)
                if g.lod == 0 and j < 2:
                    for sg in (1, -1):
                        g.box(fr, ua - grow * 0.5 - 0.12, ub + grow * 0.5 + 0.12, vb - 0.1, vb + 0.35, sg * (hw + grow) - 0.3, sg * (hw + grow) + 0.12 if sg > 0 else sg * (hw + grow) + 0.3, "Trim", back=True)
            for sg in (0, pi):                                   # cutwaters running up into refuges
                f2 = Flat(fr.P(u, 0, hw if sg == 0 else -hw), a + sg, fr.slope if sg == 0 else -fr.slope)
                if -L / 2 < u < L / 2:
                    buttress(g, f2, 0, base, -1.4, 1.7, 1.5, 4)
        if i < n and not cov:
            uc = u + w / 2
            ar = w / 2 - pw / 2
            k = 1.25
            low = gz(uc)
            vs = max(min(-th - 0.6 - arch_h(ar, k), -2.0 - arch_h(ar, k)), min(low, -th) - 30)
            P = arch(uc, vs, ar, k, ns)
            for d, nd in ((hw, 1), (-hw, -1)):
                for j in range(ns):
                    for sg, A, B in ((-1, P[j], P[j + 1]), (1, P[-1 - j], P[-2 - j])):
                        e = uc + sg * w / 2
                        g.face(fr, [(e, A[1], d), (*A, d), (*B, d), (e, B[1], d)], "Wall", (0, 0, nd))
                g.rect(fr, uc - w / 2, uc + w / 2, P[ns][1], 0, d, "Wall", back=nd < 0)
                if g.lod == 0:
                    Q = arch(uc, vs, ar + 0.6, k, ns)
                    for p, q, r, t in zip(P[:-1], P[1:], Q[1:], Q[:-1]):
                        g.face(fr, [(*p, d + nd * 0.16), (*q, d + nd * 0.16), (*r, d + nd * 0.16), (*t, d + nd * 0.16)], "Trim", (0, 0, nd))
                        g.face(fr, [(*t, d + nd * 0.16), (*r, d + nd * 0.16), (*r, d), (*t, d)], "Trim", ((t[0] + r[0]) / 2 - uc, 1, 0))
            for p, q in zip(P[:-1], P[1:]):
                g.face(fr, [(*p, hw), (*q, hw), (*q, -hw), (*p, -hw)], "Wall", (uc - (p[0] + q[0]) / 2, -1, 0))
    g.face(fr, [(-L / 2, 0, -hw), (L / 2, 0, -hw), (L / 2, 0, hw), (-L / 2, 0, hw)], "Wood" if cov else "Flag", (0, 1, 0))
    if not cov:
        for sg in (0, pi):
            f2 = Flat(fr.P(0, 0, hw if sg == 0 else -hw), a + sg, fr.slope if sg == 0 else -fr.slope)
            F = [(f2, -L / 2, L / 2, 0)]
            corbels(g, F, 0, 0.5, 1.1)
            course(g, F, -0.2, 0.9)
            battlement(g, F, 0, 1.0, 0.55, 0.45, 2.6, 0.4)
            for i in range(n + 1):
                u = min(max(-L / 2 + w * i, -L / 2 + 0.7), L / 2 - 0.7)
                x, y, z = f2.P(u, 0, 0.5)
                pinnacle(g, x, y, z - 1.2, 1.15, 6.2)
    else:
        for d in (-hw, hw):
            g.box(fr, -L / 2, L / 2, -0.75, 0, d - 0.25, d + 0.25, "WoodDark", back=True)
            for i in range(n):                                   # timber raking struts from pier heads
                u = -L / 2 + w * i
                if g.lod < 2:
                    for s0, s1 in ((u + pw * .4, u + w * 0.36), (u + w - pw * .4, u + w * 0.64)):
                        g.beam(fr.P(s0, -th - 3.5, d * 0.9), fr.P(s1, -0.6, d * 0.9), 0.45, "WoodDark")
            m = max(6, round(L / 3.0))
            for i in range(m + 1):
                u = -L / 2 + L * i / m
                g.beam(fr.P(u, 0, d), fr.P(u, 3.7, d), 0.32, "WoodDark")
                if g.lod == 0 and i < m:
                    uu = L / m
                    g.beam(fr.P(u, 2.6, d), fr.P(u + uu * 0.3, 3.6, d), 0.16, "WoodDark")
                    g.beam(fr.P(u + uu, 2.6, d), fr.P(u + uu * 0.7, 3.6, d), 0.16, "WoodDark")
                    g.beam(fr.P(u, 0.2, d), fr.P(u + uu, 1.1, d), 0.12, "Wood")
                    g.beam(fr.P(u + uu, 0.2, d), fr.P(u, 1.1, d), 0.12, "Wood")
            for v in (1.15, 3.7):
                g.beam(fr.P(-L / 2, v, d), fr.P(L / 2, v, d), 0.28, "WoodDark")
        for sg in (-1, 1):
            g.face(fr, [(-L / 2 - .4, 3.4, sg * (hw + 0.8)), (L / 2 + .4, 3.4, sg * (hw + 0.8)), (L / 2 + .4, 7.4, 0), (-L / 2 - .4, 7.4, 0)], "Roof", (0, 0.6, sg),
                   [(0, 0), (L / 4, 0), (L / 4, 1.3), (0, 1.3)])
            g.face(fr, [(-L / 2 - .4, 3.3, sg * (hw + 0.8)), (L / 2 + .4, 3.3, sg * (hw + 0.8)), (L / 2 + .4, 7.3, 0), (-L / 2 - .4, 7.3, 0)], "WoodDark", (0, -0.6, -sg))
        g.beam(fr.P(-L / 2 - .4, 7.45, 0), fr.P(L / 2 + .4, 7.45, 0), 0.3, "Metal")
        for q in (-0.5, 0, 0.5):
            x, y, z = fr.P(q * (L - 1), 7.4, 0)
            finial(g, (x, y), z, 2.2)


def skybridge(g, b, rnd):
    """Enclosed high-level passage carried on one flying arch between two towers."""
    (x0, y0, z0), (x1, y1, z1) = b["from"], b["to"]
    L = math.hypot(x1 - x0, y1 - y0)
    a = math.atan2(y1 - y0, x1 - x0) - pi / 2
    fr0 = Flat((0, 0, 0), a, (z1 - z0) / L)
    hw = 1.8
    n = max(2, round(L / 3.0))
    ns = [8, 4, 2][g.lod]
    for sg in (0, pi):
        fr = Flat(fr0.P(0, 0, hw if sg == 0 else -hw), a + sg, fr0.slope if sg == 0 else -fr0.slope)
        F = [(fr, -L / 2, L / 2, 0)]
        stage(g, F, 0, 4.2, n, dict(w=1.2, s=0.9, h=1.6, kind="lancet"), rnd)
        course(g, F, -0.2, 0.9)
        course(g, F, 3.9, 0.8)
        ar = L / 2
        P = [(-ar + L * i / (2 * ns), -0.9 - 0.5 * ar * (1 - sin(pi * i / (2 * ns)))) for i in range(2 * ns + 1)]
        for p, q in zip(P[:-1], P[1:]):
            g.face(fr, [(p[0], p[1], 0), (q[0], q[1], 0), (q[0], 0, 0), (p[0], 0, 0)], "Wall", (0, 0, 1))
            if sg == 0:
                g.face(fr, [(p[0], p[1], 0), (q[0], q[1], 0), (q[0], q[1], -2 * hw), (p[0], p[1], -2 * hw)], "Trim", (0, -1, 0))
        g.face(fr, [(-L / 2, 4.2, 0.4), (L / 2, 4.2, 0.4), (L / 2, 7.4, -hw), (-L / 2, 7.4, -hw)], "Roof", (0, 0.5, 1))
    g.beam(fr0.P(-L / 2, 7.45, 0), fr0.P(L / 2, 7.45, 0), 0.25, "Metal")


def boathouse(g, b, rnd):
    """Timber-framed boathouse: two-tier steep slate roof, dormers, carved gables, fleche, jetties."""
    W, D = 15.0, 22.0                                           # x, y; opens to the lake (-y)
    for sx in (-1, 1):
        a = 0 if sx > 0 else pi
        fr = Flat((sx * W / 2, 0, 0), a)
        g.box(fr, -D / 2, D / 2, -7, 1.0, -0.6, 0.4, "Wall", back=True)
        n = 6
        g.rect(fr, -D / 2, D / 2, 1.0, 5.0, 0, "Wood")
        for i in range(n + 1):
            u = -D / 2 + D * i / n
            g.box(fr, u - 0.2, u + 0.2, 1.0, 5.0, 0, 0.25, "WoodDark")
            if i < n and g.lod < 2:
                uc = u + D / n / 2
                glass(g, fr, uc, 2.3, 3.4, 0.7, arch(uc, 3.4, 0.7, 1.6, 4), 0.06, "Window" if i % 2 else "WindowDark")
                P = arch(uc, 3.4, 0.7, 1.6, 4)
                band(g, fr, [(uc - 0.7, 2.3)] + P + [(uc + 0.7, 2.3)], [(uc - 0.92, 2.2)] + arch(uc, 3.4, 0.92, 1.6, 4) + [(uc + 0.92, 2.2)], 0, 0.18, "WoodDark")
                g.beam(fr.P(u + 0.2, 1.2, 0.1), fr.P(uc - 0.9, 2.2, 0.1), 0.14, "WoodDark")
                g.beam(fr.P(u + D / n - 0.2, 1.2, 0.1), fr.P(uc + 0.9, 2.2, 0.1), 0.14, "WoodDark")
        for v in (1.0, 5.0):
            g.box(fr, -D / 2 - .2, D / 2 + .2, v - 0.18, v + 0.18, 0, 0.32, "WoodDark")
        # lower skirt roof, clerestory, main roof
        y0 = D / 2 + 1.0
        t = TILE["Roof"]
        g.face(fr, [(-y0, 4.5, 1.4), (y0, 4.5, 1.4), (y0, 7.4, -1.6), (-y0, 7.4, -1.6)], "Roof", (0, 1, 1), [(0, 0), (2 * y0 / t, 0), (2 * y0 / t, 4.2 / t), (0, 4.2 / t)])
        g.face(fr, [(-y0, 4.4, 1.4), (y0, 4.4, 1.4), (y0, 7.3, -1.6), (-y0, 7.3, -1.6)], "WoodDark", (0, -1, -1))
        g.rect(fr, -D / 2, D / 2, 7.2, 8.6, -1.6, "Wood")
        for i in range(9):
            g.box(fr, -D / 2 + D * i / 8 - 0.12, -D / 2 + D * i / 8 + 0.12, 7.2, 8.6, -1.6, -1.4, "WoodDark")
        dz, dx = 19.0 - 8.2, W / 2 - 0.7
        g.face(fr, [(-y0, 8.2, -0.7), (y0, 8.2, -0.7), (y0, 19.0, -W / 2), (-y0, 19.0, -W / 2)], "Roof", (0, 0.5, 1),
               [(0, 0), (2 * y0 / t, 0), (2 * y0 / t, math.hypot(dz, dx) / t), (0, math.hypot(dz, dx) / t)])
        g.face(fr, [(-y0, 8.1, -0.7), (y0, 8.1, -0.7), (y0, 18.9, -W / 2), (-y0, 18.9, -W / 2)], "WoodDark", (0, -0.5, -1))
        for i in range(4):
            f2 = Flat(fr.P(0, 0, -1.9), a)
            dormer(g, f2, -D / 2 + D * (i + 0.5) / 4, 8.9, 1.9, 2.4, 2.4, rnd, steep=2.0)
    for sy in (-1, 1):
        a = -pi / 2 if sy < 0 else pi / 2
        fr = Flat((0, sy * D / 2, 0), a)
        hw = W / 2
        if sy < 0:                                              # lake front: boat arch
            P = arch(0, 2.6, 3.9, 1.35, 8 if g.lod == 0 else 3)
            m = len(P) // 2
            for i in range(m):
                for sg, A, B in ((-1, P[i], P[i + 1]), (1, P[-1 - i], P[-2 - i])):
                    g.face(fr, [(sg * hw, A[1], 0), (*A, 0), (*B, 0), (sg * hw, B[1], 0)], "Wood", (0, 0, 1))
            for sg in (-1, 1):
                g.rect(fr, min(sg * hw, sg * 3.9), max(sg * hw, sg * 3.9), -0.5, 2.6, 0, "Wood")
            g.rect(fr, -hw, hw, P[m][1], 8.4, 0, "Wood")
            band(g, fr, [(-3.9, -0.5)] + P + [(3.9, -0.5)], [(-4.4, -0.5)] + arch(0, 2.6, 4.4, 1.35, m) + [(4.4, -0.5)], -0.4, 0.3, "WoodDark")
            g.rect(fr, -3.9, 3.9, -0.5, 7, -D + 1, "WoodDark")
        else:
            g.rect(fr, -hw, hw, -2, 8.4, 0, "Wood")
            portal(g, fr, 0, 0.5, 2.4, 2.4, rnd, False)
        g.face(fr, [(-hw + 0.8, 8.4, 0), (hw - 0.8, 8.4, 0), (0, 18.9, 0)], "Wood", (0, 0, 1))
        for v, x in ((8.4, hw), (12.0, 4.4), (15.0, 2.4)):
            g.beam(fr.P(-x, v, 0.12), fr.P(x, v, 0.12), 0.35, "WoodDark")
        for x in (-4.6, -2.3, 0, 2.3, 4.6):
            g.beam(fr.P(x, 8.4, 0.1), fr.P(x, 8.4 + (hw - 0.8 - abs(x)) * 1.56, 0.1), 0.26, "WoodDark")
        for sg in (-1, 1):
            g.beam(fr.P(sg * (hw - 0.5), 8.0, 1.0), fr.P(0, 19.2, 1.0), 0.5, "WoodDark")
            g.beam(fr.P(sg * 4.4, 8.4, 0.2), fr.P(sg * 1.2, 13.5, 0.2), 0.2, "WoodDark")
        x, y, z = fr.P(0, 19.1, 1.0)
        finial(g, (x, y), z, 2.6, "Metal", 0.16)
    g.beam((0, -D / 2 - 1, 19.1), (0, D / 2 + 1, 19.1), 0.3, "Metal")

    def f():
        F = ring_frames(8, 1.1, 17.6)
        stage(g, F, 0, 3.6, 1, dict(w=0.5, s=1.2, h=1.2, kind="louvre", dep=0.2, hood=False), rnd)
        spire(g, 8, 1.1, 21.4, 8.0, rnd, 0, 1.25)
    f()
    for sx in (-1, 1):                                          # jetties
        x0, x1 = sx * 8.2, sx * 10.6
        fr = Flat((0, 0, 0), -pi / 2)
        g.box(fr, min(x0, x1), max(x0, x1), 0.35, 0.6, -6, 21, "Wood", back=True)
        for i in range(8):
            for x in (x0, x1):
                g.beam((x, 5 - i * 3.6, -8), (x, 5 - i * 3.6, 1.5), 0.3, "WoodDark")


# ------------------------------------------------------------------ composition
def spec():
    L = json.load(open(os.path.join(PROJECT, "Assets", "Hogwarts", "Map", "HogwartsLayout.json"), encoding="utf-8"))
    opt = {
        # lake front
        "AstronomyTower": dict(top="crown", lucarnes=2, stairs=[(200, 88, 2.6)], hung=[(-50, 50, 1.9, 8, 10), (100, 62, 1.7, 7, 9)]),
        "CliffKeep": dict(top="gallery", lucarnes=3, r=13, h=46, roofH=50, stairs=[(160, 56, 2.8)], hung=[(-20, 30, 2.2, 8, 11)]),
        "CliffHall": dict(style="hall", crow=True, fleche=0.18, h=22, roofPitch=57, pins=True),
        "CliffTurret": dict(n=8, top="crown", lucarnes=1, h=32, roofH=20),
        "KeepSpireA": dict(n=8, r=3.3, h=62, roofH=22), "KeepSpireB": dict(n=0, r=2.7, h=70, roofH=19), "KeepSpireC": dict(n=8, r=2.3, h=54, roofH=16),
        "SouthRange": dict(storey=5.4, pins=True, oriel=0, h=19),
        "CliffTowerE": dict(top="crown", lucarnes=2, h=42, roofH=28, stairs=[(60, 48, 2.0)]),
        # great hall group
        "GreatHall": dict(style="hall", h=26, bay=8.0, flying=True, roofPitch=58, fleche=-0.22, nochimney=True, alldormer=True),
        "EntranceTower": dict(top="belfry", bart=True, h=56, roofH=44, lucarnes=3),
        "Library": dict(crow=True, storey=6.6, h=25, oriel=1),
        "HospitalWing": dict(h=22, pins=True, storey=5.4),
        "SouthEastTower": dict(n=8, top="gallery", lucarnes=2, h=48, roofH=34),
        "GrandStaircase": dict(h=34, roof="hip", storey=7.5, pins=True),
        "CentralSpire": dict(w=15, h=74, roofH=52, top="belfry", bart=True, lucarnes=3),
        "LinkRange": dict(crow=True, h=23),
        # clock court
        "ClockNorth": dict(h=19, storey=5.6), "ClockSouth": dict(h=21, crow=True), "ClockEast": dict(h=18, storey=5.0),
        "ClockTower": dict(w=17, h=60, roofH=30, top="belfry", roof="spire", lucarnes=2, bart=True),
        "ClockTurret": dict(top="crown", h=34, roofH=22, lucarnes=1),
        # cloister
        "WestRange": dict(h=25, crow=True), "CloisterNorth": dict(h=21), "CloisterEast": dict(h=23, pins=True), "CloisterSouth": dict(h=20, storey=5.0),
        "RavenclawTower": dict(n=8, top="gallery", lucarnes=3, h=68, roofH=46, hung=[(20, 44, 1.9, 8, 10)]),
        # viaduct court and north side
        "ViaductWest": dict(h=20), "ViaductEast": dict(h=18.5, crow=True), "ViaductSouth": dict(h=23, pins=True),
        "Gatehouse": dict(h=21, storey=6.5), "GateTurretW": dict(top="crown", lucarnes=1), "GateTurretE": dict(top="crown", lucarnes=1, h=36),
        "CentralRange": dict(h=27, storey=6.8), "NorthWestLink": dict(h=19), "NorthEastRange": dict(h=21, crow=True), "NorthEastLink": dict(h=18),
        "GryffindorTower": dict(top="crown", lucarnes=3, h=74, roofH=44, stairs=[(250, 84, 2.5)], hung=[(60, 52, 2.0, 8, 11), (150, 38, 1.7, 7, 9)]),
        # ledge wing
        "LedgeHall": dict(style="hall", h=20, crow=True, fleche=0.1, nochimney=True), "LedgeClock": dict(w=13, h=50, roofH=28, top="belfry", roof="spire", bart=True, lucarnes=2),
        "LedgeSpireA": dict(top="gallery", h=42, roofH=28, lucarnes=1), "LedgeSpireB": dict(n=8, r=4.4, top="crown", h=32, roofH=20, lucarnes=1),
        "LedgeSpireC": dict(n=8, h=36), "LedgeSpireD": dict(n=0, h=46),
    }
    out = []
    for c in L["castle"]:
        b = dict(c)
        b.update(opt.get(b["id"], {}))
        out.append(b)
    T = lambda id, x, z, **k: out.append(dict(dict(id=id, x=x, z=z, type="rtower"), **k))
    S = lambda id, x, z, **k: out.append(dict(dict(id=id, x=x, z=z, type="stower", roof="spire"), **k))
    # junction towers break up the long ranges and hide their corners
    T("TurretCloisterSW", -137, -36, r=4.8, n=8, h=36, roofH=22, top="crown", lucarnes=1)
    S("TowerCloisterNE", -64, 38, w=11, h=40, roofH=26, top="gallery", lucarnes=2)
    T("TurretNorthWest", -127, 70, r=5.2, h=34, roofH=24, top="gallery", lucarnes=1)
    S("TowerViaductSW", -69, 72, w=10, h=34, roofH=24, top="belfry", lucarnes=1)
    T("TurretViaductSE", -11, 71, r=3.6, n=8, h=38, roofH=18)
    T("TurretClockNW", 54, 49, r=4.5, h=33, roofH=20, top="crown", lucarnes=1)
    S("TowerClockSW", 52, -9, w=10, h=36, roofH=26, top="gallery", lucarnes=1)
    T("TurretLibrary", -126, -70, r=3.8, n=8, h=40, roofH=20)
    T("TurretHospital", 81, -72, r=3.4, h=34, roofH=17)
    T("TurretGreatHallW", -76, -66, r=3.6, n=8, h=42, roofH=20)
    T("TurretStairE", 2, -2, r=3.8, n=8, h=52, roofH=24)
    T("TurretStairW", -42, -38, r=3.8, n=8, h=48, roofH=22)
    T("TurretSouthRange", 21, -116, r=3.8, n=8, h=33, roofH=17)
    T("LedgeTurret", 290, -166, r=4.2, h=30, roofH=20, top="crown", lucarnes=1, y=46)
    out.append(dict(id="SkybridgeWest", type="sky", **{"from": [-137, -95, 76], "to": [-124, -84, 73]}))
    out.append(dict(id="SkybridgeStair", type="sky", **{"from": [-2, -15, 82], "to": [47, -12, 78]}))
    for b in L["bridges"]:
        if b["type"] in ("viaduct", "covered"):
            out.append(dict(b))
    out.append(dict(id="Boathouse", type="boathouse", x=-60, z=-152, y=20.6))
    return L, out


def generate(b, lod, gh):
    rnd = random.Random(zlib.crc32(b["id"].encode()))
    random.seed(zlib.crc32(b["id"].encode()))
    g = G(lod)
    t = b["type"]
    if t in ("rtower", "stower"):
        tower(g, b, rnd)
    elif t == "wing":
        wing(g, b, rnd)
    elif t == "court":
        court(g, b, rnd)
    elif t == "wall":
        curtain(g, b, rnd)
    elif t in ("viaduct", "covered"):
        bridge(g, b, rnd, gh)
    elif t == "sky":
        skybridge(g, b, rnd)
    elif t == "boathouse":
        boathouse(g, b, rnd)
    return g


def position(b):
    if b["type"] == "wall":
        return [0, b.get("y", CASTLE_Y), 0]
    if "from" in b:
        f, t = b["from"], b["to"]
        return [(f[0] + t[0]) / 2, (f[2] + t[2]) / 2, (f[1] + t[1]) / 2]
    return [b["x"], b.get("y", CASTLE_Y), b["z"]]                # Unity order x, y up, z


def to_object(g, name, coll):
    me = bpy.data.meshes.new(name)
    nv, nf = len(g.v), len(g.f)
    sizes = np.fromiter((len(f) for f in g.f), np.int32, nf)
    me.vertices.add(nv)
    me.vertices.foreach_set("co", np.asarray(g.v, np.float32).ravel())
    me.loops.add(nv)
    me.loops.foreach_set("vertex_index", np.arange(nv, dtype=np.int32))
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.concatenate(([0], np.cumsum(sizes)[:-1])).astype(np.int32))
    for m in g.mats:
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
    me.polygons.foreach_set("material_index", np.asarray(g.m, np.int32))
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.asarray(g.uv, np.float32).ravel())
    me.update(calc_edges=True)
    me.validate()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    N = np.asarray(g.nr, np.float32)
    N /= np.maximum(1e-6, np.linalg.norm(N, axis=1))[:, None]
    if len(me.loops) == nv:
        me.normals_split_custom_set(N.tolist())
    else:
        print("WARN loops changed", name, len(me.loops), nv)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def ground_fn(L):
    R, S = L["world"]["heightRes"], L["world"]["size"]
    H = np.fromfile(os.path.join(PROJECT, "Assets", "Hogwarts", "Terrain", "heights.bytes"), dtype="<f4").reshape(R, R)
    return lambda x, z: float(H[int(np.clip(round((z + S / 2) / S * (R - 1)), 0, R - 1)), int(np.clip(round((x + S / 2) / S * (R - 1)), 0, R - 1))])


def build(only=None, export=True, lods=(0, 1, 2)):
    """Generate (a subset of) the castle; returns a triangle report."""
    L, items = spec()
    gh = ground_fn(L)
    scn = bpy.data.scenes.get(SCENE) or bpy.data.scenes.new(SCENE)
    coll = bpy.data.collections.get("HogwartsCastle")
    if coll is None:
        coll = bpy.data.collections.new("HogwartsCastle")
        scn.collection.children.link(coll)
    os.makedirs(OUT, exist_ok=True)
    mpath = os.path.join(OUT, "manifest.json")
    man = json.load(open(mpath)) if os.path.exists(mpath) else {}
    win = bpy.context.window
    prev = win.scene
    win.scene = scn
    rep = {}
    try:
        for b in items:
            if only and b["id"] not in only:
                continue
            for o in [o for o in coll.objects if o.name.rsplit("_LOD", 1)[0] == b["id"]]:
                me = o.data
                bpy.data.objects.remove(o)
                bpy.data.meshes.remove(me)
            pos = position(b)
            obs, slots, tris = [], [], []
            for lod in lods:
                g = generate(b, lod, gh)
                ob = to_object(g, f"{b['id']}_LOD{lod}", coll)
                obs.append(ob)
                slots.append(list(g.mats))
                tris.append(int(sum(len(f) - 2 for f in g.f)))
            if export:
                for o in scn.objects:
                    o.select_set(False)
                for o in obs:
                    o.hide_set(False)
                    o.select_set(True)
                bpy.context.view_layer.objects.active = obs[0]
                bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, b["id"] + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                         apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                                         mesh_smooth_type="OFF", use_triangles=True, use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, path_mode="STRIP")
                man[b["id"]] = dict(type=b["type"], pos=pos, slots=slots, tris=tris)
            for o in obs:                                        # preview placement in Blender
                o.location = (pos[0], pos[2], pos[1])
                o.hide_set(not o.name.endswith(f"_LOD{lods[0]}"))
            rep[b["id"]] = tris
        if export:
            json.dump(man, open(mpath, "w"), indent=1)
    finally:
        win.scene = prev
    return rep

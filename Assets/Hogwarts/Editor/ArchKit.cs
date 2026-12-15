using System;
using System.Collections.Generic;
using UnityEngine;
using D = System.Collections.Generic.Dictionary<string, object>;

namespace Hogwarts.EditorTools
{
    /// <summary>Procedural castle architecture. Every function builds one modular piece in local
    /// space (origin at the piece's footprint centre, y = 0 at ground) for a given LOD (0,1,2).</summary>
    public static class ArchKit
    {
        const float Floor = 4.6f;
        const float PlinthTop = 1.4f;

        // ======================================================================= wing
        public static MB Wing(D b, int lod)
        {
            var m = new MB();
            float w = b.F("w"), d = b.F("d"), h = b.F("h");
            string roof = b.S("roof", "gable");
            bool tall = b.B("tallWindows"), butt = b.B("buttress"), gate = b.B("gate");
            float x0 = -w / 2, x1 = w / 2, z0 = -d / 2, z1 = d / 2;

            if (lod < 2) m.Box(Slot.Trim, new Vector3(x0 - 0.5f, -12, z0 - 0.5f), new Vector3(x1 + 0.5f, PlinthTop, z1 + 0.5f));
            m.Box(Slot.Wall, new Vector3(x0, lod < 2 ? PlinthTop : -12, z0), new Vector3(x1, h, z1), roof == "crenel");
            if (lod < 2) m.Box(Slot.Trim, new Vector3(x0 - 0.45f, h - 0.8f, z0 - 0.45f), new Vector3(x1 + 0.45f, h, z1 + 0.45f), roof == "crenel");
            if (lod == 0 && !tall)
                for (float y = PlinthTop + Floor; y < h - 2; y += Floor)
                    m.Box(Slot.Trim, new Vector3(x0 - 0.18f, y - 0.15f, z0 - 0.18f), new Vector3(x1 + 0.18f, y + 0.15f, z1 + 0.18f), false);

            // windows on all faces long enough
            var faces = new List<(Vector3 c, Vector3 n, Vector3 t, float len)>
            {
                (new Vector3(0, 0, z0), Vector3.back, Vector3.right, w), (new Vector3(0, 0, z1), Vector3.forward, Vector3.right, w),
                (new Vector3(x0, 0, 0), Vector3.left, Vector3.forward, d), (new Vector3(x1, 0, 0), Vector3.right, Vector3.forward, d)
            };
            foreach (var f in faces)
            {
                if (f.len < 8) continue;
                bool longFace = f.len >= Mathf.Max(w, d) - 0.1f;
                float spacing = tall ? 7.5f : 4.4f;
                int nw = Mathf.Max(1, Mathf.FloorToInt((f.len - 4) / spacing));
                float step = (f.len - 4) / nw;
                for (int i = 0; i < nw; i++)
                {
                    float s = -f.len / 2 + 2 + step * (i + 0.5f);
                    bool gateBay = gate && longFace && Mathf.Abs(s) < 5;
                    if (tall)
                    {
                        float wh = h * 0.58f;
                        if (!gateBay) m.Window(f.c + f.t * s + Vector3.up * (PlinthTop + 2.2f + wh / 2), f.n, 3.0f, wh, lod == 0);
                    }
                    else
                    {
                        int row = 0;
                        for (float y = PlinthTop + 0.5f; y + 3.0f < h - 1.2f; y += Floor, row++)
                        {
                            if (gateBay && y < 12) continue;
                            if (lod == 2 && row % 2 == 1) continue;
                            m.Window(f.c + f.t * s + Vector3.up * (y + 1.6f), f.n, 1.45f, 2.6f, lod == 0);
                        }
                    }
                    if (butt && lod < 2 && longFace && i < nw - 1)
                    {
                        float bs = s + step / 2;
                        Vector3 bc = f.c + f.t * bs;
                        float yaw = Mathf.Atan2(f.n.x, f.n.z) * Mathf.Rad2Deg;
                        m.BoxR(Slot.Trim, bc + f.n * 0.9f + Vector3.up * (h * 0.42f), new Vector3(1.4f, h * 0.84f, 1.8f), yaw);
                        m.BoxR(Slot.Trim, bc + f.n * 0.55f + Vector3.up * (h * 0.9f), new Vector3(1.1f, h * 0.2f, 1.1f), yaw);
                        if (lod == 0) m.Pyramid(Slot.Roof, bc + f.n * 0.55f + Vector3.up * h, 0.6f, 0.6f, 3.2f);
                    }
                }
            }

            if (gate)
            {
                foreach (var f in faces)
                {
                    if (f.len < Mathf.Max(w, d) - 0.1f) continue;
                    // dark arched gateway with heavy trim surround
                    Vector3 c = f.c + Vector3.up * 5.2f + f.n * 0.06f;
                    Vector3 right = Vector3.Cross(Vector3.up, f.n);
                    m.Poly(Slot.WoodDark, new[] { c - right * 3 - Vector3.up * 5, c + right * 3 - Vector3.up * 5, c + right * 3 + Vector3.up * 2.2f, c + Vector3.up * 5, c - right * 3 + Vector3.up * 2.2f }, f.n);
                    if (lod < 2)
                    {
                        float yaw = Mathf.Atan2(f.n.x, f.n.z) * Mathf.Rad2Deg;
                        m.BoxR(Slot.Trim, c - right * 3.5f - Vector3.up * 1.4f + f.n * 0.3f, new Vector3(1, 7.2f, 0.8f), yaw);
                        m.BoxR(Slot.Trim, c + right * 3.5f - Vector3.up * 1.4f + f.n * 0.3f, new Vector3(1, 7.2f, 0.8f), yaw);
                        m.Beam(Slot.Trim, c - right * 3.6f + Vector3.up * 2.2f + f.n * 0.3f, c + Vector3.up * 5.8f + f.n * 0.3f, 1.0f, 0.8f);
                        m.Beam(Slot.Trim, c + right * 3.6f + Vector3.up * 2.2f + f.n * 0.3f, c + Vector3.up * 5.8f + f.n * 0.3f, 1.0f, 0.8f);
                    }
                    if (lod == 0)
                    {
                        // lanterns either side of the gate
                        foreach (float sgn in new[] { -1f, 1f })
                        {
                            Vector3 lp = c + right * sgn * 4.6f + Vector3.up * 0.8f + f.n * 0.6f;
                            m.BoxC(Slot.Lantern, lp, new Vector3(0.45f, 0.7f, 0.45f));
                            m.BoxC(Slot.Metal, lp + Vector3.up * 0.45f, new Vector3(0.6f, 0.15f, 0.6f));
                        }
                    }
                }
            }

            // roof
            bool alongX = w >= d;
            if (roof == "gable")
            {
                float pitch = b.F("roofPitch", 52);
                float ridge = Mathf.Min(w, d) / 2 * Mathf.Tan(pitch * Mathf.Deg2Rad);
                m.Gable(Slot.Roof, Slot.Wall, x0, x1, z0, z1, h, ridge, alongX, lod == 2 ? 0.3f : 0.7f);
                if (lod < 2)
                {
                    // ridge cresting
                    if (alongX) m.Box(Slot.Metal, new Vector3(x0 - 0.7f, h + ridge - 0.05f, -0.15f), new Vector3(x1 + 0.7f, h + ridge + 0.35f, 0.15f));
                    else m.Box(Slot.Metal, new Vector3(-0.15f, h + ridge - 0.05f, z0 - 0.7f), new Vector3(0.15f, h + ridge + 0.35f, z1 + 0.7f));
                }
                if (lod == 0)
                {
                    Dormers(m, x0, x1, z0, z1, h, ridge, alongX);
                    // chimneys
                    float len = alongX ? w : d;
                    for (int i = -1; i <= 1; i += 2)
                    {
                        if (len < 24 && i > 0) break;
                        Vector3 c = alongX ? new Vector3(i * w * 0.3f, 0, d * 0.18f) : new Vector3(w * 0.18f, 0, i * d * 0.3f);
                        m.Box(Slot.Trim, new Vector3(c.x - 0.9f, h, c.z - 0.9f), new Vector3(c.x + 0.9f, h + ridge + 2.6f, c.z + 0.9f));
                        m.Box(Slot.Trim, new Vector3(c.x - 1.1f, h + ridge + 2.6f, c.z - 1.1f), new Vector3(c.x + 1.1f, h + ridge + 3.0f, c.z + 1.1f));
                    }
                    // corner pinnacles
                    foreach (var cx in new[] { x0, x1 })
                        foreach (var cz in new[] { z0, z1 })
                        {
                            m.Box(Slot.Trim, new Vector3(cx - 0.7f, h - 0.8f, cz - 0.7f), new Vector3(cx + 0.7f, h + 2.2f, cz + 0.7f));
                            m.Pyramid(Slot.Roof, new Vector3(cx, h + 2.2f, cz), 0.75f, 0.75f, 3.2f);
                        }
                }
                if (b.B("tallWindows") && lod < 2)
                {
                    // rose windows in the gable ends
                    if (alongX)
                    {
                        m.VDisc(Slot.Window, new Vector3(x0 - 0.06f, h + ridge * 0.38f, 0), Vector3.left, Mathf.Min(3.2f, d * 0.14f), lod == 0 ? 16 : 10);
                        m.VDisc(Slot.Window, new Vector3(x1 + 0.06f, h + ridge * 0.38f, 0), Vector3.right, Mathf.Min(3.2f, d * 0.14f), lod == 0 ? 16 : 10);
                    }
                }
            }
            else if (roof == "hip")
            {
                float ridge = Mathf.Min(w, d) / 2 * Mathf.Tan(48 * Mathf.Deg2Rad);
                m.Hip(Slot.Roof, x0, x1, z0, z1, h, ridge, lod == 2 ? 0.3f : 0.7f);
                if (lod == 0) Dormers(m, x0, x1, z0, z1, h, ridge, alongX);
            }
            else // crenel: parapet walk with battlements
            {
                float pt = 0.8f;
                if (lod == 0)
                {
                    m.Merlons(Slot.Wall, new Vector3(x0 + pt / 2, h, z0 + pt / 2), new Vector3(x1 - pt / 2, h, z0 + pt / 2), pt);
                    m.Merlons(Slot.Wall, new Vector3(x0 + pt / 2, h, z1 - pt / 2), new Vector3(x1 - pt / 2, h, z1 - pt / 2), pt);
                    m.Merlons(Slot.Wall, new Vector3(x0 + pt / 2, h, z0 + pt / 2), new Vector3(x0 + pt / 2, h, z1 - pt / 2), pt);
                    m.Merlons(Slot.Wall, new Vector3(x1 - pt / 2, h, z0 + pt / 2), new Vector3(x1 - pt / 2, h, z1 - pt / 2), pt);
                }
                else
                {
                    m.Box(Slot.Wall, new Vector3(x0, h, z0), new Vector3(x1, h + 0.9f, z0 + pt));
                    m.Box(Slot.Wall, new Vector3(x0, h, z1 - pt), new Vector3(x1, h + 0.9f, z1));
                }
            }
            return m;
        }

        static void Dormers(MB m, float x0, float x1, float z0, float z1, float h, float ridge, bool alongX)
        {
            float len = alongX ? x1 - x0 : z1 - z0;
            float half = alongX ? (z1 - z0) / 2 : (x1 - x0) / 2;
            int n = Mathf.FloorToInt(len / 10f);
            for (int i = 0; i < n; i++)
            {
                float s = -len / 2 + (i + 0.5f) * len / n;
                foreach (float side in new[] { -1f, 1f })
                {
                    float inset = half * 0.42f;
                    float baseY = h + ridge * (inset / half) - 0.8f;
                    Vector3 nrm = alongX ? new Vector3(0, 0, side) : new Vector3(side, 0, 0);
                    Vector3 c = alongX ? new Vector3(s, baseY, side * (half - inset)) : new Vector3(side * (half - inset), baseY, s);
                    // body: projects outward from roof plane
                    Vector3 front = c + nrm * 1.6f;
                    Vector3 right = Vector3.Cross(Vector3.up, nrm);
                    float dw = 1.3f, dh = 2.6f;
                    var bodyMin = Vector3.Min(front - right * dw + Vector3.zero, c + right * dw - nrm * 1.2f);
                    var bodyMax = Vector3.Max(front - right * dw, c + right * dw - nrm * 1.2f) + Vector3.up * dh;
                    m.Box(Slot.Wall, bodyMin, bodyMax, false);
                    m.Window(front + Vector3.up * (dh * 0.48f), nrm, 1.1f, 1.7f, false, true);
                    // small gable cap
                    if (alongX) m.Gable(Slot.Roof, Slot.Wall, bodyMin.x, bodyMax.x, bodyMin.z, bodyMax.z, bodyMax.y, 1.4f, false, 0.25f);
                    else m.Gable(Slot.Roof, Slot.Wall, bodyMin.x, bodyMax.x, bodyMin.z, bodyMax.z, bodyMax.y, 1.4f, true, 0.25f);
                }
            }
        }

        // ======================================================================= round tower
        public static MB RoundTower(D b, int lod)
        {
            var m = new MB();
            float r = b.F("r"), h = b.F("h"), roofH = b.F("roofH", r * 2.5f);
            int segs = lod == 0 ? 24 : lod == 1 ? 16 : 10;
            var c = Vector2.zero;
            if (lod < 2) m.Frustum(Slot.Trim, c, r + 1.0f, r + 0.4f, -12, 2.2f, segs, true);
            m.Cyl(Slot.Wall, c, r, lod < 2 ? 2.2f : -12, h, segs);
            if (lod == 0)
                for (float y = 2.2f + Floor * 2; y < h - 4; y += Floor * 2)
                    m.Cyl(Slot.Trim, c, r + 0.22f, y, y + 0.35f, segs, true);
            // windows
            int row = 0;
            for (float y = 5.5f; y < h - 4.5f; y += Floor + 0.6f, row++)
            {
                if (lod == 2 && row % 2 == 1) continue;
                int count = Mathf.Clamp(Mathf.RoundToInt(2 * Mathf.PI * r / 5.5f), 4, 10);
                for (int i = 0; i < count; i++)
                {
                    float a = (i + (row % 2) * 0.5f) * Mathf.PI * 2 / count + 0.2f;
                    var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    m.Window(dir * (r * Mathf.Cos(Mathf.PI / segs)) + Vector3.up * y, dir, 1.3f, 2.4f, lod == 0);
                }
            }
            float top = h;
            float rr = r;
            // machicolation / corbelled crown
            if (lod < 2)
            {
                m.Frustum(Slot.Trim, c, r, r + 0.9f, h - 2.2f, h - 0.8f, segs);
                m.Cyl(Slot.Trim, c, r + 0.9f, h - 0.8f, h + 0.2f, segs);
            }
            if (b.B("balcony"))
            {
                m.Disc(Slot.Flag, c, r + 0.9f, h + 0.2f, segs, true);
                if (lod == 0)
                {
                    for (int i = 0; i < segs; i++)
                    {
                        float a0 = i * Mathf.PI * 2 / segs, a1 = (i + 1) * Mathf.PI * 2 / segs;
                        var p0 = new Vector3(Mathf.Cos(a0), 0, Mathf.Sin(a0)) * (r + 0.55f) + Vector3.up * (h + 0.2f);
                        var p1 = new Vector3(Mathf.Cos(a1), 0, Mathf.Sin(a1)) * (r + 0.55f) + Vector3.up * (h + 0.2f);
                        if (i % 2 == 0) m.BoxR(Slot.Wall, (p0 + p1) / 2 + Vector3.up * 0.7f, new Vector3(0.6f, 1.4f, (p1 - p0).magnitude), Mathf.Atan2((p1 - p0).x, (p1 - p0).z) * Mathf.Rad2Deg);
                        else m.BoxR(Slot.Wall, (p0 + p1) / 2 + Vector3.up * 0.35f, new Vector3(0.6f, 0.7f, (p1 - p0).magnitude), Mathf.Atan2((p1 - p0).x, (p1 - p0).z) * Mathf.Rad2Deg);
                    }
                }
                rr = r * 0.62f;
                m.Cyl(Slot.Wall, c, rr, h + 0.2f, h + 12, segs);
                int count = 6;
                for (int i = 0; i < count; i++)
                {
                    float a = i * Mathf.PI * 2 / count;
                    var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    m.Window(dir * (rr * Mathf.Cos(Mathf.PI / segs)) + Vector3.up * (h + 6), dir, 1.4f, 4.2f, lod == 0);
                }
                if (lod < 2) m.Cyl(Slot.Trim, c, rr + 0.4f, h + 11.4f, h + 12.2f, segs);
                top = h + 12;
            }
            string roof = b.S("roof", "cone");
            if (roof == "cone")
            {
                float rb = rr + 1.3f;
                m.Frustum(Slot.Roof, c, rb, rb * 0.82f, top, top + roofH * 0.12f, segs);
                m.Frustum(Slot.Roof, c, rb * 0.82f, 0, top + roofH * 0.12f, top + roofH, segs);
                if (lod < 2) m.Disc(Slot.Roof, c, rb, top, segs, false);
                if (lod < 2)
                {
                    m.Cyl(Slot.Metal, c, 0.14f, top + roofH - 1, top + roofH + 3.2f, 6);
                    m.Blob(Slot.Gold, new Vector3(0, top + roofH + 1.4f, 0), Vector3.one * 0.38f, lod == 0 ? 1 : 0);
                }
                if (lod == 0 && r >= 8)
                {
                    // lucarnes (small dormers) on the cone
                    for (int i = 0; i < 4; i++)
                    {
                        float a = i * Mathf.PI / 2 + 0.6f;
                        var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                        float yy = top + roofH * 0.22f;
                        float rad = rb * 0.82f * (1 - 0.12f) * 0.95f;
                        var pc = dir * rad + Vector3.up * yy;
                        var right = Vector3.Cross(Vector3.up, dir);
                        m.Box(Slot.Wall, Vector3.Min(pc - right * 0.9f - dir * 1.2f, pc + right * 0.9f + dir * 0.6f), Vector3.Max(pc - right * 0.9f - dir * 1.2f, pc + right * 0.9f + dir * 0.6f) + Vector3.up * 2.0f, false);
                        m.Window(pc + dir * 0.6f + Vector3.up * 1.0f, dir, 0.9f, 1.4f, false);
                        m.Pyramid(Slot.Roof, pc + Vector3.up * 2.0f, 1.1f, 1.1f, 1.8f);
                    }
                }
            }
            // stair turret clinging to big towers
            if (r >= 9 && lod < 2)
            {
                float a = 2.3f;
                var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                var tc = new Vector2(dir.x, dir.z) * (r + 1.4f);
                float th = h * 0.78f;
                int ts = lod == 0 ? 12 : 8;
                m.Cyl(Slot.Wall, tc, 2.6f, -6, th, ts);
                m.Cyl(Slot.Trim, tc, 3.0f, th - 0.6f, th + 0.2f, ts);
                m.Frustum(Slot.Roof, tc, 3.4f, 0, th + 0.2f, th + 8, ts);
                for (float y = 6; y < th - 3; y += 6.5f)
                    m.Window(new Vector3(tc.x, 0, tc.y) + dir * 2.55f + Vector3.up * y, dir, 0.8f, 1.6f, false);
            }
            return m;
        }

        // ======================================================================= square tower
        public static MB SquareTower(D b, int lod)
        {
            var m = new MB();
            float w = b.F("w"), h = b.F("h"), roofH = b.F("roofH", w * 1.5f);
            float hw = w / 2;
            if (lod < 2) m.Box(Slot.Trim, new Vector3(-hw - 0.7f, -12, -hw - 0.7f), new Vector3(hw + 0.7f, 2.2f, hw + 0.7f));
            m.Box(Slot.Wall, new Vector3(-hw, lod < 2 ? 2.2f : -12, -hw), new Vector3(hw, h, hw), true);
            if (lod < 2) m.Box(Slot.Trim, new Vector3(-hw - 0.5f, h - 1.0f, -hw - 0.5f), new Vector3(hw + 0.5f, h, hw + 0.5f));
            if (lod == 0)
                for (float y = 2.2f + Floor * 2; y < h - 4; y += Floor * 2)
                    m.Box(Slot.Trim, new Vector3(-hw - 0.2f, y, -hw - 0.2f), new Vector3(hw + 0.2f, y + 0.35f, hw + 0.2f), false);
            bool clock = b.B("clock");
            var dirs = new[] { Vector3.forward, Vector3.back, Vector3.left, Vector3.right };
            foreach (var n in dirs)
            {
                var t = Vector3.Cross(Vector3.up, n);
                int count = Mathf.Max(1, Mathf.FloorToInt((w - 3) / 4.2f));
                int row = 0;
                for (float y = 5f; y < h - (clock ? 11 : 4.5f); y += Floor + 0.4f, row++)
                {
                    if (lod == 2 && row % 2 == 1) continue;
                    for (int i = 0; i < count; i++)
                    {
                        float s = -w / 2 + 1.5f + (w - 3) * (i + 0.5f) / count;
                        m.Window(n * hw + t * s + Vector3.up * y, n, 1.4f, 2.6f, lod == 0);
                    }
                }
                if (clock)
                {
                    m.VDisc(Slot.Clock, n * (hw + 0.12f) + Vector3.up * (h - 6.5f), n, w * 0.3f, lod == 0 ? 24 : 12);
                    if (lod < 2) m.VDisc(Slot.Trim, n * (hw + 0.06f) + Vector3.up * (h - 6.5f), n, w * 0.34f, lod == 0 ? 24 : 12);
                }
                else if (h > 40)
                {
                    // tall lancet in upper stage
                    m.Window(n * hw + Vector3.up * (h - 7), n, 1.8f, 5.2f, lod == 0);
                }
            }
            // corner bartizans
            if (lod < 2)
            {
                int ts = lod == 0 ? 10 : 6;
                foreach (var sx in new[] { -1f, 1f })
                    foreach (var sz in new[] { -1f, 1f })
                    {
                        var tc = new Vector2(sx * (hw + 0.2f), sz * (hw + 0.2f));
                        float br = Mathf.Clamp(w * 0.11f, 1.2f, 2.0f);
                        m.Frustum(Slot.Trim, tc, 0.4f, br, h - 4.2f, h - 2.4f, ts);
                        m.Cyl(Slot.Wall, tc, br, h - 2.4f, h + 2.4f, ts);
                        m.Frustum(Slot.Roof, tc, br + 0.35f, 0, h + 2.4f, h + 2.4f + br * 3.2f, ts);
                        if (lod == 0) m.Window(new Vector3(tc.x, 0, tc.y) + new Vector3(sx, 0, sz).normalized * br + Vector3.up * (h + 0.4f), new Vector3(sx, 0, sz), 0.6f, 1.3f, false);
                    }
            }
            string roof = b.S("roof", "spire");
            if (roof == "spire")
            {
                m.Frustum(Slot.Roof, Vector2.zero, hw * 1.02f, hw * 0.55f, h, h + roofH * 0.15f, 8, false, false, -1, Mathf.PI / 8);
                m.Frustum(Slot.Roof, Vector2.zero, hw * 0.55f, 0, h + roofH * 0.15f, h + roofH, 8, false, false, -1, Mathf.PI / 8);
            }
            else m.Pyramid(Slot.Roof, new Vector3(0, h, 0), hw + 0.6f, hw + 0.6f, roofH);
            if (lod < 2)
            {
                m.Cyl(Slot.Metal, Vector2.zero, 0.16f, h + roofH - 1, h + roofH + 4, 6);
                m.Blob(Slot.Gold, new Vector3(0, h + roofH + 1.8f, 0), Vector3.one * 0.45f, lod == 0 ? 1 : 0);
            }
            return m;
        }

        // ======================================================================= courtyard
        public static MB Court(D b, int lod)
        {
            var m = new MB();
            float w = b.F("w"), d = b.F("d");
            const float y = 0.06f;
            m.Quad(Slot.Flag, new Vector3(-w / 2 - 1, y, -d / 2 - 1), new Vector3(w / 2 + 1, y, -d / 2 - 1), new Vector3(w / 2 + 1, y, d / 2 + 1), new Vector3(-w / 2 - 1, y, d / 2 + 1), Vector3.up);
            if (b.B("arcade"))
            {
                float ins = 6f;
                float ix0 = -w / 2 + ins, ix1 = w / 2 - ins, iz0 = -d / 2 + ins, iz1 = d / 2 - ins;
                m.Quad(Slot.Grass, new Vector3(ix0 + 1, y + 0.03f, iz0 + 1), new Vector3(ix1 - 1, y + 0.03f, iz0 + 1), new Vector3(ix1 - 1, y + 0.03f, iz1 - 1), new Vector3(ix0 + 1, y + 0.03f, iz1 - 1), Vector3.up);
                // paths crossing lawn
                m.Quad(Slot.Flag, new Vector3(-1.4f, y + 0.05f, iz0 + 1), new Vector3(1.4f, y + 0.05f, iz0 + 1), new Vector3(1.4f, y + 0.05f, iz1 - 1), new Vector3(-1.4f, y + 0.05f, iz1 - 1), Vector3.up);
                m.Quad(Slot.Flag, new Vector3(ix0 + 1, y + 0.05f, -1.4f), new Vector3(ix1 - 1, y + 0.05f, -1.4f), new Vector3(ix1 - 1, y + 0.05f, 1.4f), new Vector3(ix0 + 1, y + 0.05f, 1.4f), Vector3.up);
                if (lod < 2)
                {
                    // columns + lean-to arcade roof on all four sides
                    var corners = new[] { new Vector3(ix0, 0, iz0), new Vector3(ix1, 0, iz0), new Vector3(ix1, 0, iz1), new Vector3(ix0, 0, iz1) };
                    var outer = new[] { new Vector3(-w / 2, 0, -d / 2), new Vector3(w / 2, 0, -d / 2), new Vector3(w / 2, 0, d / 2), new Vector3(-w / 2, 0, d / 2) };
                    for (int k = 0; k < 4; k++)
                    {
                        var a = corners[k]; var bb = corners[(k + 1) % 4];
                        float len = (bb - a).magnitude; int nc = Mathf.FloorToInt(len / 3.6f);
                        for (int i = 0; i <= nc; i++)
                        {
                            var p = Vector3.Lerp(a, bb, (float)i / nc);
                            if (lod == 0) { m.Cyl(Slot.Trim, new Vector2(p.x, p.z), 0.32f, 0, 3.6f, 8); m.BoxC(Slot.Trim, p + Vector3.up * 3.75f, new Vector3(0.9f, 0.3f, 0.9f)); m.BoxC(Slot.Trim, p + Vector3.up * 0.2f, new Vector3(0.9f, 0.4f, 0.9f)); }
                            else m.BoxC(Slot.Trim, p + Vector3.up * 1.95f, new Vector3(0.6f, 3.9f, 0.6f));
                        }
                        // beam along column line
                        m.Box(Slot.Trim, Vector3.Min(a, bb) + new Vector3(-0.5f, 3.9f, -0.5f), Vector3.Max(a, bb) + new Vector3(0.5f, 4.6f, 0.5f));
                        var oa = outer[k]; var ob = outer[(k + 1) % 4];
                        m.Quad(Slot.Roof, a + Vector3.up * 4.6f, bb + Vector3.up * 4.6f, ob + Vector3.up * 6.4f, oa + Vector3.up * 6.4f, Vector3.up);
                        m.Quad(Slot.Wood, a + Vector3.up * 4.55f, bb + Vector3.up * 4.55f, ob + Vector3.up * 6.35f, oa + Vector3.up * 6.35f, Vector3.down);
                    }
                }
            }
            if (b.B("fountain") && lod < 2) Fountain(m, Vector3.zero, lod);
            if (lod == 0)
            {
                foreach (var sx in new[] { -1f, 1f })
                    foreach (var sz in new[] { -1f, 1f })
                        LampPost(m, new Vector3(sx * (w / 2 - 3.5f), 0, sz * (d / 2 - 3.5f)));
            }
            return m;
        }

        public static void Fountain(MB m, Vector3 c, int lod)
        {
            int s = lod == 0 ? 12 : 8;
            var c2 = new Vector2(c.x, c.z);
            m.Cyl(Slot.Trim, c2, 4.6f, c.y, c.y + 0.9f, s, false);
            m.Cyl(Slot.Trim, c2, 4.0f, c.y + 0.9f, c.y + 0.25f, s, false); // inner wall (inverted ring)
            m.Disc(Slot.Trim, c2, 4.6f, c.y + 0.9f, s, true);
            m.Disc(Slot.WaterSimple, c2, 4.05f, c.y + 0.92f, s, true);
            m.Cyl(Slot.Trim, c2, 0.5f, c.y, c.y + 3.0f, 8);
            m.Frustum(Slot.Trim, c2, 0.6f, 1.7f, c.y + 2.8f, c.y + 3.3f, s, true);
            m.Disc(Slot.WaterSimple, c2, 1.5f, c.y + 3.32f, s, true);
            m.Blob(Slot.Gold, c + Vector3.up * 3.9f, Vector3.one * 0.35f, 1);
        }

        public static void LampPost(MB m, Vector3 p, float h = 3.4f)
        {
            m.Cyl(Slot.Metal, new Vector2(p.x, p.z), 0.11f, p.y, p.y + h, 6);
            m.BoxC(Slot.Lantern, p + Vector3.up * (h + 0.35f), new Vector3(0.42f, 0.6f, 0.42f));
            m.Pyramid(Slot.Metal, p + Vector3.up * (h + 0.65f), 0.3f, 0.3f, 0.4f);
        }

        // ======================================================================= curtain wall (world-ish coords relative to origin)
        public static MB CurtainWall(D b, int lod, Vector3 origin)
        {
            var m = new MB();
            float h = b.F("h", 9);
            var pts = new List<Vector3>();
            foreach (var o in b.A("points")) { var p = J.V2(o); pts.Add(new Vector3(p.x, 0, p.y) - new Vector3(origin.x, 0, origin.z)); }
            var castleCentre = new Vector3(-origin.x, 0, -origin.z);
            for (int i = 0; i < pts.Count - 1; i++)
            {
                var a = pts[i]; var c = pts[i + 1];
                var dir = (c - a); float len = dir.magnitude; dir /= len;
                float yaw = Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg;
                var mid = (a + c) / 2;
                m.BoxR(Slot.Wall, mid + Vector3.up * ((h - 16) / 2), new Vector3(3.2f, h + 16, len), yaw);
                var outN = Vector3.Cross(Vector3.up, dir);
                if (Vector3.Dot(outN, mid - castleCentre) < 0) outN = -outN;
                if (lod == 0)
                {
                    m.Merlons(Slot.Wall, a + outN * 1.3f + Vector3.up * h, c + outN * 1.3f + Vector3.up * h, 0.6f);
                    m.BoxR(Slot.Trim, mid + outN * 1.7f + Vector3.up * (h - 0.9f), new Vector3(0.4f, 0.4f, len), yaw);
                    for (float s = 6; s < len - 4; s += 8) m.BoxR(Slot.Trim, a + dir * s + outN * 1.9f + Vector3.up * (h * 0.4f - 4), new Vector3(1.2f, h * 0.8f + 8, 1.2f), yaw);
                }
                else if (lod == 1) m.BoxR(Slot.Wall, mid + outN * 1.3f + Vector3.up * (h + 0.6f), new Vector3(0.6f, 1.2f, len), yaw);
            }
            int ts = lod == 0 ? 16 : lod == 1 ? 10 : 8;
            foreach (var p in pts)
            {
                var c2 = new Vector2(p.x, p.z);
                m.Cyl(Slot.Wall, c2, 3.4f, -16, h + 6, ts);
                if (lod < 2) { m.Frustum(Slot.Trim, c2, 3.4f, 4.0f, h + 4.6f, h + 5.6f, ts); m.Cyl(Slot.Trim, c2, 4.0f, h + 5.6f, h + 6.4f, ts); }
                m.Frustum(Slot.Roof, c2, 4.4f, 0, h + 6.2f, h + 16, ts);
                if (lod < 2) for (int i = 0; i < 3; i++)
                    {
                        float a = i * 2.1f + 0.5f; var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                        m.Window(p + dir * 3.35f + Vector3.up * (h + 1.5f), dir, 0.9f, 1.8f, lod == 0);
                    }
            }
            return m;
        }

        // ======================================================================= bridges (world coords, origin = 0)
        public static MB Viaduct(Vector3 from, Vector3 to, float width, int lod, Func<float, float, float> ground)
        {
            var m = new MB();
            var flat = new Vector3(to.x - from.x, 0, to.z - from.z);
            float L = flat.magnitude; var dir = flat / L; var side = Vector3.Cross(Vector3.up, dir);
            int spans = Mathf.Max(2, Mathf.RoundToInt(L / 14f));
            float spanLen = L / spans, pierW = 3.0f, hw = width / 2;
            Func<float, Vector3> at = s => new Vector3(from.x, 0, from.z) + dir * s;
            Func<float, float> deck = s => Mathf.Lerp(from.y, to.y, s / L);
            float yaw = Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg;
            int K = lod == 0 ? 10 : lod == 1 ? 6 : 4;
            for (int i = 0; i < spans; i++)
            {
                float s0 = i * spanLen + (i == 0 ? 0 : pierW / 2), s1 = (i + 1) * spanLen - (i == spans - 1 ? 0 : pierW / 2);
                float clear = s1 - s0;
                float dBot = Mathf.Min(deck(s0), deck(s1)) - 1.2f;
                float rise = clear * 0.5f;
                float spring = dBot - rise - 1.0f;
                // pier (at end of span)
                if (i < spans - 1)
                {
                    float sp = (i + 1) * spanLen;
                    var pc = at(sp);
                    float g = Mathf.Min(ground(pc.x + side.x * hw, pc.z + side.z * hw), ground(pc.x - side.x * hw, pc.z - side.z * hw), ground(pc.x, pc.z)) - 3;
                    float top = deck(sp) - 1.2f;
                    m.BoxR(Slot.Wall, pc + Vector3.up * ((g + top) / 2), new Vector3(width + 1.2f, top - g, pierW), yaw);
                    if (lod < 2)
                    {
                        // cutwater buttresses on pier faces
                        m.BoxR(Slot.Trim, pc + side * (hw + 1.1f) + Vector3.up * ((g + spring) / 2), new Vector3(1.4f, spring - g, pierW * 0.8f), yaw);
                        m.BoxR(Slot.Trim, pc - side * (hw + 1.1f) + Vector3.up * ((g + spring) / 2), new Vector3(1.4f, spring - g, pierW * 0.8f), yaw);
                        m.BoxR(Slot.Trim, pc + Vector3.up * (spring + 0.3f), new Vector3(width + 2.6f, 0.6f, pierW + 0.6f), yaw);
                    }
                }
                // arch: spandrel faces on both sides + soffit
                for (int k = 0; k < K; k++)
                {
                    float t0 = (float)k / K, t1 = (float)(k + 1) / K;
                    float a0 = Mathf.PI * (1 - t0), a1 = Mathf.PI * (1 - t1);
                    float sA = s0 + clear * (0.5f + 0.5f * Mathf.Cos(a0)), sB = s0 + clear * (0.5f + 0.5f * Mathf.Cos(a1));
                    float yA = spring + rise * Mathf.Sin(a0) + (deck(sA) - deck(s0)), yB = spring + rise * Mathf.Sin(a1) + (deck(sB) - deck(s0));
                    foreach (float sg in new[] { -1f, 1f })
                    {
                        var off = side * sg * (hw + 0.6f);
                        var pA = at(sA) + off; var pB = at(sB) + off;
                        m.Quad(Slot.Wall, pA + Vector3.up * yA, pB + Vector3.up * yB, pB + Vector3.up * (deck(sB) - 1.2f), pA + Vector3.up * (deck(sA) - 1.2f), side * sg);
                        if (lod < 2)
                        {
                            // voussoir ring
                            var nA = new Vector3(0, Mathf.Sin(a0), 0) * 0.9f; var nB = new Vector3(0, Mathf.Sin(a1), 0) * 0.9f;
                            var ringOff = side * sg * 0.15f;
                            var dA = dir * (Mathf.Cos(a0) * 0.9f); var dB = dir * (Mathf.Cos(a1) * 0.9f);
                            m.Quad(Slot.Trim, pA + ringOff + Vector3.up * yA, pB + ringOff + Vector3.up * yB, pB + ringOff + Vector3.up * yB + nB + dB, pA + ringOff + Vector3.up * yA + nA + dA, side * sg);
                        }
                    }
                    var lA = at(sA) - side * (hw + 0.6f) + Vector3.up * yA; var rA = at(sA) + side * (hw + 0.6f) + Vector3.up * yA;
                    var lB = at(sB) - side * (hw + 0.6f) + Vector3.up * yB; var rB = at(sB) + side * (hw + 0.6f) + Vector3.up * yB;
                    m.Quad(Slot.Wall, lA, rA, rB, lB, Vector3.down);
                }
                // springing walls from pier faces down are covered by piers; fill the strip between pier top and spring
            }
            // deck slab
            for (int i = 0; i < spans; i++)
            {
                float s0 = i * spanLen, s1 = (i + 1) * spanLen;
                var a = at(s0); var c = at(s1);
                Vector3 l0 = a - side * (hw + 0.6f), r0 = a + side * (hw + 0.6f), l1 = c - side * (hw + 0.6f), r1 = c + side * (hw + 0.6f);
                float y0 = deck(s0), y1 = deck(s1);
                m.Quad(Slot.Flag, l0 + Vector3.up * y0, r0 + Vector3.up * y0, r1 + Vector3.up * y1, l1 + Vector3.up * y1, Vector3.up);
                m.Quad(Slot.Trim, r0 + Vector3.up * y0, r1 + Vector3.up * y1, r1 + Vector3.up * (y1 - 1.2f), r0 + Vector3.up * (y0 - 1.2f), side);
                m.Quad(Slot.Trim, l0 + Vector3.up * y0, l1 + Vector3.up * y1, l1 + Vector3.up * (y1 - 1.2f), l0 + Vector3.up * (y0 - 1.2f), -side);
                // parapets
                foreach (float sg in new[] { -1f, 1f })
                {
                    var o = side * sg * (hw + 0.3f);
                    Vector3 p0 = a + o + Vector3.up * y0, p1 = c + o + Vector3.up * y1;
                    if (lod < 2)
                    {
                        m.Beam(Slot.Trim, p0 + Vector3.up * 0.6f, p1 + Vector3.up * 0.6f, 0.6f, 1.2f);
                        m.Beam(Slot.Trim, p0 + Vector3.up * 1.25f, p1 + Vector3.up * 1.25f, 0.8f, 0.15f);
                    }
                    else m.Beam(Slot.Trim, p0 + Vector3.up * 0.6f, p1 + Vector3.up * 0.6f, 0.6f, 1.2f);
                    if (lod == 0 && i % 2 == 0) LampPost(m, a + side * sg * (hw - 0.2f) + Vector3.up * y0, 3.0f);
                }
            }
            return m;
        }

        public static MB CoveredBridge(Vector3 from, Vector3 to, float width, int lod, Func<float, float, float> ground)
        {
            var m = new MB();
            var flat = new Vector3(to.x - from.x, 0, to.z - from.z);
            float L = flat.magnitude; var dir = flat / L; var side = Vector3.Cross(Vector3.up, dir);
            float hw = width / 2;
            Func<float, Vector3> at = s => new Vector3(from.x, 0, from.z) + dir * s;
            Func<float, float> deck = s => Mathf.Lerp(from.y, to.y, s / L);
            float yaw = Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg;
            // tall stone piers
            int piers = Mathf.RoundToInt(L / 24f);
            for (int i = 1; i < piers; i++)
            {
                float s = i * L / piers; var p = at(s);
                float g = ground(p.x, p.z) - 3; float top = deck(s) - 0.6f;
                m.BoxR(Slot.Wall, p + Vector3.up * ((g + top) / 2), new Vector3(width + 2.0f, top - g, 2.6f), yaw);
                if (lod < 2) m.BoxR(Slot.Trim, p + Vector3.up * (top - 0.4f), new Vector3(width + 2.8f, 0.8f, 3.4f), yaw);
                if (lod < 2) m.BoxR(Slot.Trim, p + Vector3.up * (g + 4), new Vector3(width + 3.0f, 8, 3.4f), yaw);
            }
            float bay = 2.6f; int bays = Mathf.CeilToInt(L / bay); bay = L / bays;
            for (int i = 0; i < bays; i++)
            {
                float s0 = i * bay, s1 = (i + 1) * bay;
                var a = at(s0); var c = at(s1); float y0 = deck(s0), y1 = deck(s1);
                // deck
                Vector3 l0 = a - side * hw, r0 = a + side * hw, l1 = c - side * hw, r1 = c + side * hw;
                m.Quad(Slot.Wood, l0 + Vector3.up * y0, r0 + Vector3.up * y0, r1 + Vector3.up * y1, l1 + Vector3.up * y1, Vector3.up);
                m.Quad(Slot.WoodDark, l0 + Vector3.up * (y0 - 0.7f), r0 + Vector3.up * (y0 - 0.7f), r1 + Vector3.up * (y1 - 0.7f), l1 + Vector3.up * (y1 - 0.7f), Vector3.down);
                foreach (float sg in new[] { -1f, 1f })
                {
                    var o = side * sg * hw;
                    m.Quad(Slot.WoodDark, a + o + Vector3.up * (y0 - 0.7f), c + o + Vector3.up * (y1 - 0.7f), c + o + Vector3.up * (y1 + (lod < 2 ? 1.1f : 3.4f)), a + o + Vector3.up * (y0 + (lod < 2 ? 1.1f : 3.4f)), side * sg);
                    if (lod < 2)
                    {
                        m.BoxR(Slot.Wood, a + o + Vector3.up * (y0 + 1.7f), new Vector3(0.3f, 3.4f, 0.3f), yaw);
                        m.Beam(Slot.Wood, a + o + Vector3.up * (y0 + 3.4f), c + o + Vector3.up * (y1 + 3.4f), 0.35f, 0.35f);
                        m.Beam(Slot.Wood, a + o + Vector3.up * (y0 + 1.15f), c + o + Vector3.up * (y1 + 1.15f), 0.25f, 0.2f);
                        if (lod == 0) m.Beam(Slot.Wood, a + o + Vector3.up * (y0 + 1.2f), c + o + Vector3.up * (y1 + 3.3f), 0.18f, 0.18f);
                    }
                }
                // roof (per bay gable)
                float ry = Mathf.Max(y0, y1) + 3.5f;
                var mid = (a + c) / 2;
                var old = m.M;
                m.M = Matrix4x4.TRS(mid, Quaternion.Euler(0, yaw - 90, 0), Vector3.one) ;
                m.Gable(Slot.WoodDark, Slot.WoodDark, -bay / 2 - 0.01f, bay / 2 + 0.01f, -hw, hw, ry, 1.6f, true, 0.6f);
                m.M = old;
            }
            return m;
        }

        public static MB Stairs(Vector3 from, Vector3 to, float width, int lod)
        {
            var m = new MB();
            var flat = new Vector3(to.x - from.x, 0, to.z - from.z);
            float L = flat.magnitude; var dir = flat / L; var side = Vector3.Cross(Vector3.up, dir);
            float drop = from.y - to.y; int steps = Mathf.CeilToInt(drop / 0.2f);
            float run = L / steps, rise = drop / steps, hw = width / 2;
            float yaw = Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg;
            Vector3 b0 = new Vector3(from.x, 0, from.z);
            if (lod == 0)
            {
                for (int i = 0; i < steps; i++)
                {
                    float y = from.y - (i + 1) * rise;
                    var c = b0 + dir * (run * (i + 0.5f));
                    m.BoxR(Slot.Flag, c + Vector3.up * (y - 0.4f + rise / 2), new Vector3(width, 0.8f + rise, run), yaw);
                }
            }
            else
            {
                var p0 = b0; var p1 = b0 + dir * L;
                m.Quad(Slot.Flag, p0 - side * hw + Vector3.up * from.y, p0 + side * hw + Vector3.up * from.y, p1 + side * hw + Vector3.up * to.y, p1 - side * hw + Vector3.up * to.y, Vector3.up);
            }
            foreach (float sg in new[] { -1f, 1f })
            {
                var o = side * sg * (hw + 0.35f);
                Vector3 p0 = b0 + o, p1 = b0 + dir * L + o;
                m.Quad(Slot.Wall, p0 + Vector3.up * (from.y + 1.0f), p1 + Vector3.up * (to.y + 1.0f), p1 + Vector3.up * (to.y - 8), p0 + Vector3.up * (from.y - 8), side * sg);
                m.Quad(Slot.Wall, p0 + Vector3.up * (from.y + 1.0f) - side * sg * 0.7f, p1 + Vector3.up * (to.y + 1.0f) - side * sg * 0.7f, p1 + Vector3.up * (to.y - 8) - side * sg * 0.7f, p0 + Vector3.up * (from.y - 8) - side * sg * 0.7f, -side * sg);
                m.Quad(Slot.Trim, p0 + Vector3.up * (from.y + 1.0f), p1 + Vector3.up * (to.y + 1.0f), p1 + Vector3.up * (to.y + 1.0f) - side * sg * 0.7f, p0 + Vector3.up * (from.y + 1.0f) - side * sg * 0.7f, Vector3.up);
            }
            return m;
        }

        // ======================================================================= sites
        public static MB Boathouse(int lod)
        {
            var m = new MB();
            m.Box(Slot.Wall, new Vector3(-7.5f, -6, -11), new Vector3(7.5f, 1.2f, 11));
            // timber house on stone base, open to the lake (south, -z)
            m.Box(Slot.WoodDark, new Vector3(-7, 1.2f, -10.5f), new Vector3(7, 6.8f, 10.5f), false);
            m.Poly(Slot.Metal, new[] { new Vector3(-4.2f, 1.2f, -10.56f), new Vector3(4.2f, 1.2f, -10.56f), new Vector3(4.2f, 5.6f, -10.56f), new Vector3(0, 6.6f, -10.56f), new Vector3(-4.2f, 5.6f, -10.56f) }, Vector3.back);
            m.Gable(Slot.Roof, Slot.WoodDark, -7, 7, -10.5f, 10.5f, 6.8f, 9.5f, false, lod == 2 ? 0.4f : 0.9f);
            if (lod < 2)
            {
                // steep roof with two rows of dormers and a ridge finial
                if (lod == 0) Dormers(m, -7, 7, -10.5f, 10.5f, 6.8f, 9.5f, false);
                m.Cyl(Slot.Metal, new Vector2(0, -10.2f), 0.12f, 16.3f, 19.5f, 5, true);
                foreach (var sx in new[] { -1f, 1f })
                    for (int i = 0; i < 3; i++)
                        m.Window(new Vector3(sx * 7, 4.2f, -5 + i * 5), new Vector3(sx, 0, 0), 1.1f, 1.6f, false, false);
                // timber framing
                foreach (var sx in new[] { -7.05f, 7.05f })
                    for (int i = 0; i <= 4; i++) m.Box(Slot.Wood, new Vector3(sx - 0.15f, 1.2f, -10.5f + i * 5.25f - 0.2f), new Vector3(sx + 0.15f, 6.8f, -10.5f + i * 5.25f + 0.2f));
                // dock
                m.Box(Slot.Wood, new Vector3(-2, 0.6f, -26), new Vector3(2, 1.0f, -10.5f));
                for (int i = 0; i < 6; i++)
                    foreach (var sx in new[] { -1.8f, 1.8f })
                    {
                        m.Cyl(Slot.WoodDark, new Vector2(sx, -12 - i * 2.8f), 0.18f, -4, 1.6f, 6, true);
                        if (lod == 0 && i % 3 == 2) LampPost(m, new Vector3(sx, 1.0f, -12 - i * 2.8f), 1.8f);
                    }
                // boats
                m.Blob(Slot.Wood, new Vector3(-4.2f, 0.35f, -18), new Vector3(1.0f, 0.45f, 2.8f), 1);
                m.Blob(Slot.Wood, new Vector3(4.0f, 0.35f, -21), new Vector3(1.0f, 0.45f, 2.6f), 1);
                m.Blob(Slot.Wood, new Vector3(0, 0.35f, -6), new Vector3(1.1f, 0.5f, 3.0f), 1);
            }
            return m;
        }

        public static MB Greenhouse(float w, float d, int lod)
        {
            var m = new MB();
            float x0 = -w / 2, x1 = w / 2, z0 = -d / 2, z1 = d / 2, wh = 3.0f;
            m.Box(Slot.Trim, new Vector3(x0 - 0.2f, -1.5f, z0 - 0.2f), new Vector3(x1 + 0.2f, 0.8f, z1 + 0.2f));
            m.Box(Slot.Glass, new Vector3(x0, 0.8f, z0), new Vector3(x1, wh, z1), false);
            bool alongX = w >= d;
            float ridge = Mathf.Min(w, d) / 2 * Mathf.Tan(38 * Mathf.Deg2Rad);
            m.Gable(Slot.Glass, Slot.Glass, x0, x1, z0, z1, wh, ridge, alongX, 0.15f);
            if (lod < 2)
            {
                // white frames
                float len = alongX ? w : d;
                for (float s = -len / 2; s <= len / 2 + 0.01f; s += 2f)
                {
                    foreach (float sg in new[] { -1f, 1f })
                    {
                        Vector3 p = alongX ? new Vector3(s, 0, sg * (d / 2 + 0.03f)) : new Vector3(sg * (w / 2 + 0.03f), 0, s);
                        m.BoxC(Slot.Trim, p + Vector3.up * (0.8f + (wh - 0.8f) / 2), new Vector3(0.14f, wh - 0.8f, 0.14f));
                        if (lod == 0)
                        {
                            Vector3 top = alongX ? new Vector3(s, wh + ridge + 0.05f, 0) : new Vector3(0, wh + ridge + 0.05f, s);
                            m.Beam(Slot.Trim, p + Vector3.up * (wh + 0.03f), top, 0.12f, 0.12f);
                        }
                    }
                }
                if (alongX) m.Box(Slot.Trim, new Vector3(x0 - 0.2f, wh + ridge - 0.05f, -0.12f), new Vector3(x1 + 0.2f, wh + ridge + 0.3f, 0.12f));
                else m.Box(Slot.Trim, new Vector3(-0.12f, wh + ridge - 0.05f, z0 - 0.2f), new Vector3(0.12f, wh + ridge + 0.3f, z1 + 0.2f));
                // door
                Vector3 dn = alongX ? Vector3.left : Vector3.back;
                Vector3 dc = alongX ? new Vector3(x0 - 0.04f, 1.9f, 0) : new Vector3(0, 1.9f, z0 - 0.04f);
                var rt = Vector3.Cross(Vector3.up, dn);
                m.Quad(Slot.WoodDark, dc - rt * 0.8f - Vector3.up * 1.1f, dc + rt * 0.8f - Vector3.up * 1.1f, dc + rt * 0.8f + Vector3.up * 1.1f, dc - rt * 0.8f + Vector3.up * 1.1f, dn);
                if (lod == 0)
                    for (int i = 0; i < 6; i++)
                    {
                        Vector3 p = alongX ? new Vector3(x0 + 2 + i * (w - 4) / 5, 0.5f, z0 - 1.2f) : new Vector3(x0 - 1.2f, 0.5f, z0 + 2 + i * (d - 4) / 5);
                        m.Blob(Slot.Hedge, p, new Vector3(0.8f, 0.7f, 0.8f), 1, 0.15f, i);
                    }
            }
            return m;
        }

        public static MB Hut(int lod)
        {
            var m = new MB();
            int s = lod == 0 ? 16 : lod == 1 ? 10 : 8;
            m.Cyl(Slot.Rock, Vector2.zero, 5.5f, -2, 3.8f, s);
            m.Frustum(Slot.WoodDark, Vector2.zero, 6.8f, 0, 3.6f, 9.5f, s);
            if (lod < 2) m.Disc(Slot.WoodDark, Vector2.zero, 6.8f, 3.6f, s, false);
            var cd = new Vector3(Mathf.Cos(0.8f), 0, Mathf.Sin(0.8f));
            m.BoxC(Slot.Rock, cd * 4.6f + Vector3.up * 5.5f, new Vector3(1.6f, 11, 1.6f));
            if (lod < 2)
            {
                m.BoxC(Slot.Trim, cd * 4.6f + Vector3.up * 11.1f, new Vector3(2.0f, 0.3f, 2.0f));
                // door facing -z
                m.Poly(Slot.WoodDark, new[] { new Vector3(-1.0f, 0, -5.52f), new Vector3(1.0f, 0, -5.52f), new Vector3(1.0f, 2.3f, -5.52f), new Vector3(0, 2.9f, -5.52f), new Vector3(-1.0f, 2.3f, -5.52f) }, Vector3.back);
                foreach (float a in new[] { -2.2f, -0.9f, 1.9f })
                {
                    var d = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    m.Window(d * 5.45f + Vector3.up * 2.0f, d, 0.9f, 1.0f, false, false);
                }
                LampPost(m, new Vector3(1.8f, 0, -6.2f), 2.2f);
                // pumpkin patch with fence
                Vector3 pp = new Vector3(12, 0, -16);
                float fw = 10, fd = 7;
                var cr = new[] { pp + new Vector3(-fw, 0, -fd), pp + new Vector3(fw, 0, -fd), pp + new Vector3(fw, 0, fd), pp + new Vector3(-fw, 0, fd) };
                for (int k = 0; k < 4; k++)
                {
                    var a = cr[k]; var b2 = cr[(k + 1) % 4];
                    m.Beam(Slot.WoodDark, a + Vector3.up * 0.6f, b2 + Vector3.up * 0.6f, 0.12f, 0.12f);
                    m.Beam(Slot.WoodDark, a + Vector3.up * 1.1f, b2 + Vector3.up * 1.1f, 0.12f, 0.12f);
                    int posts = Mathf.CeilToInt((b2 - a).magnitude / 2.5f);
                    for (int i = 0; i < posts; i++) m.BoxC(Slot.WoodDark, Vector3.Lerp(a, b2, (float)i / posts) + Vector3.up * 0.6f, new Vector3(0.18f, 1.4f, 0.18f));
                }
                var rnd = new System.Random(5);
                int count = lod == 0 ? 24 : 10;
                for (int i = 0; i < count; i++)
                {
                    float sz = (0.5f + (float)rnd.NextDouble() * 1.1f) * (HogwartsBuilder.Hd ? 0.5f : 1f);
                    var p = pp + new Vector3((float)(rnd.NextDouble() * 2 - 1) * (fw - 1.5f), sz * 0.55f, (float)(rnd.NextDouble() * 2 - 1) * (fd - 1.5f));
                    m.Blob(Slot.Pumpkin, p, new Vector3(sz, sz * 0.7f, sz), lod == 0 ? 1 : 0, 0.05f, i);
                    if (lod == 0) m.Cyl(Slot.Hedge, new Vector2(p.x, p.z), 0.08f, p.y + sz * 0.6f, p.y + sz * 0.6f + 0.35f, 4);
                }
                // woodpile
                for (int i = 0; i < 6; i++) m.BoxC(Slot.Wood, new Vector3(-6.6f, 0.3f + (i / 3) * 0.55f, -2 + (i % 3) * 0.6f), new Vector3(1.8f, 0.5f, 0.5f));
            }
            return m;
        }

        public static MB Pitch(float length, float width, int lod)
        {
            var m = new MB();
            int segs = lod == 0 ? 64 : 32;
            float a = length / 2, b = width / 2, ring = 14;
            var field = new Vector3[segs]; var outer = new Vector3[segs];
            for (int i = 0; i < segs; i++)
            {
                float t = i * Mathf.PI * 2 / segs;
                field[i] = new Vector3(Mathf.Cos(t) * a, 0.08f, Mathf.Sin(t) * b);
                outer[i] = new Vector3(Mathf.Cos(t) * (a + ring), 0.06f, Mathf.Sin(t) * (b + ring));
            }
            var uvs = new Vector2[segs];
            for (int i = 0; i < segs; i++) uvs[i] = new Vector2(field[i].x / 30f, field[i].z / 30f);
            m.Poly(Slot.Pitch, field, Vector3.up, uvs);
            for (int i = 0; i < segs; i++)
            {
                int j = (i + 1) % segs;
                m.Quad(Slot.Gravel, field[i] - Vector3.up * 0.02f, field[j] - Vector3.up * 0.02f, outer[j], outer[i], Vector3.up);
            }
            if (lod < 2)
            {
                // markings
                m.Box(Slot.Trim, new Vector3(-0.15f, 0.08f, -b), new Vector3(0.15f, 0.11f, b));
                for (int i = 0; i < 24; i++)
                {
                    float t0 = i * Mathf.PI * 2 / 24, t1 = (i + 1) * Mathf.PI * 2 / 24;
                    m.Beam(Slot.Trim, new Vector3(Mathf.Cos(t0) * 9, 0.1f, Mathf.Sin(t0) * 9), new Vector3(Mathf.Cos(t1) * 9, 0.1f, Mathf.Sin(t1) * 9), 0.3f, 0.04f);
                }
            }
            // goal hoops
            foreach (float end in new[] { -1f, 1f })
            {
                float gx = end * (a - 9);
                for (int k = -1; k <= 1; k++)
                {
                    float hh = k == 0 ? 18 : 15;
                    var gp = new Vector3(gx, 0, k * 7);
                    m.Cyl(Slot.Gold, new Vector2(gp.x, gp.z), 0.22f, 0, hh, lod == 0 ? 8 : 5);
                    int rs = lod == 0 ? 16 : lod == 1 ? 10 : 6;
                    float R = 1.6f;
                    for (int i = 0; i < rs; i++)
                    {
                        float t0 = i * Mathf.PI * 2 / rs, t1 = (i + 1) * Mathf.PI * 2 / rs;
                        m.Beam(Slot.Gold, gp + new Vector3(0, hh + R + Mathf.Sin(t0) * R, Mathf.Cos(t0) * R), gp + new Vector3(0, hh + R + Mathf.Sin(t1) * R, Mathf.Cos(t1) * R), 0.22f, 0.22f);
                    }
                }
            }
            // spectator towers + grandstands
            var fabrics = new[] { Slot.FabricRed, Slot.FabricGold, Slot.FabricBlue, Slot.FabricGreen };
            int towers = 12;
            for (int i = 0; i < towers; i++)
            {
                float t = i * Mathf.PI * 2 / towers + 0.13f;
                var p = new Vector3(Mathf.Cos(t) * (a + ring + 5), 0, Mathf.Sin(t) * (b + ring + 5));
                float th = 15 + (i % 3) * 3;
                var fab = fabrics[i % 4];
                float yaw = -t * Mathf.Rad2Deg + 90;
                if (lod == 0)
                {
                    foreach (var sx in new[] { -2.8f, 2.8f })
                        foreach (var sz in new[] { -2.8f, 2.8f })
                            m.BoxC(Slot.WoodDark, p + new Vector3(sx, th / 2 - 3, sz), new Vector3(0.45f, th - 6, 0.45f));
                    m.Beam(Slot.WoodDark, p + new Vector3(-2.8f, 0, -2.8f), p + new Vector3(2.8f, th - 6, 2.8f), 0.25f, 0.25f);
                    m.Beam(Slot.WoodDark, p + new Vector3(2.8f, 0, -2.8f), p + new Vector3(-2.8f, th - 6, 2.8f), 0.25f, 0.25f);
                }
                else m.BoxC(Slot.WoodDark, p + Vector3.up * (th / 2 - 3), new Vector3(5.6f, th - 6, 5.6f));
                m.BoxC(fab, p + Vector3.up * (th - 3), new Vector3(6.6f, 6, 6.6f));
                m.BoxC(Slot.Wood, p + Vector3.up * (th - 5.8f), new Vector3(7.2f, 0.5f, 7.2f));
                m.Pyramid(fab, p + Vector3.up * th, 3.8f, 3.8f, 5.5f);
                if (lod < 2)
                {
                    m.Cyl(Slot.Metal, new Vector2(p.x, p.z), 0.08f, th + 5, th + 9, 4);
                    m.Quad(fab, p + Vector3.up * (th + 8.9f), p + Vector3.up * (th + 7.6f), p + Vector3.up * (th + 8.25f) + new Vector3(2.4f, 0, 0), p + Vector3.up * (th + 8.9f) + new Vector3(0.1f, 0, 0), Vector3.forward);
                    m.Quad(fab, p + Vector3.up * (th + 8.9f), p + Vector3.up * (th + 7.6f), p + Vector3.up * (th + 8.25f) + new Vector3(2.4f, 0, 0), p + Vector3.up * (th + 8.9f) + new Vector3(0.1f, 0, 0), Vector3.back);
                }
                // grandstand between this tower and the next
                if (lod < 2)
                {
                    float tn = (i + 1) * Mathf.PI * 2 / towers + 0.13f;
                    var q = new Vector3(Mathf.Cos(tn) * (a + ring + 5), 0, Mathf.Sin(tn) * (b + ring + 5));
                    var mid = (p + q) / 2; var dir = (q - p); float len = dir.magnitude - 8; dir.Normalize();
                    var outw = new Vector3(mid.x / (a * a), 0, mid.z / (b * b)).normalized;
                    float sy = Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg;
                    for (int k = 0; k < 3; k++)
                        m.BoxR(Slot.WoodDark, mid + outw * (k * 1.6f - 1.6f) + Vector3.up * (1 + k * 1.2f), new Vector3(1.6f, 2 + k * 2.4f, len), sy);
                    m.BoxR(fab, mid + outw * 2.0f + Vector3.up * 5.2f, new Vector3(0.3f, 2.0f, len), sy);
                }
            }
            return m;
        }

        public static MB StoneCircle(float r, int lod)
        {
            var m = new MB();
            var rnd = new System.Random(3);
            for (int i = 0; i < 12; i++)
            {
                float a = i * Mathf.PI * 2 / 12;
                var p = new Vector3(Mathf.Cos(a) * r, 0, Mathf.Sin(a) * r);
                float h = 3.2f + (float)rnd.NextDouble() * 1.8f;
                m.BoxR(Slot.Rock, p + Vector3.up * (h / 2 - 0.5f), new Vector3(1.0f + (float)rnd.NextDouble() * 0.5f, h, 1.6f + (float)rnd.NextDouble() * 0.6f), -a * Mathf.Rad2Deg + (float)rnd.NextDouble() * 12);
                if (lod == 0 && i % 3 == 0)
                {
                    float a2 = (i + 1) * Mathf.PI * 2 / 12; var p2 = new Vector3(Mathf.Cos(a2) * r, 0, Mathf.Sin(a2) * r);
                    m.Beam(Slot.Rock, p + Vector3.up * (h - 0.3f), p2 + Vector3.up * (h - 0.3f), 1.1f, 0.8f);
                }
            }
            m.Disc(Slot.Flag, Vector2.zero, r - 2.5f, 0.05f, lod == 0 ? 16 : 8, true);
            m.BoxC(Slot.Rock, new Vector3(0, 0.35f, 0), new Vector3(3, 0.7f, 1.6f));
            return m;
        }

        public static MB Gardens(float w, float d, int lod)
        {
            var m = new MB();
            m.Quad(Slot.Gravel, new Vector3(-w / 2, 0.05f, -d / 2), new Vector3(w / 2, 0.05f, -d / 2), new Vector3(w / 2, 0.05f, d / 2), new Vector3(-w / 2, 0.05f, d / 2), Vector3.up);
            var rnd = new System.Random(9);
            for (int i = 0; i < 3; i++)
                for (int j = 0; j < 2; j++)
                {
                    float cx = -w / 2 + (i + 0.5f) * w / 3, cz = -d / 2 + (j + 0.5f) * d / 2;
                    float bw = w / 3 - 6, bd = d / 2 - 6;
                    m.Quad(Slot.Grass, new Vector3(cx - bw / 2, 0.08f, cz - bd / 2), new Vector3(cx + bw / 2, 0.08f, cz - bd / 2), new Vector3(cx + bw / 2, 0.08f, cz + bd / 2), new Vector3(cx - bw / 2, 0.08f, cz + bd / 2), Vector3.up);
                    float hh = lod == 2 ? 0.9f : 1.0f;
                    m.Box(Slot.Hedge, new Vector3(cx - bw / 2, 0, cz - bd / 2), new Vector3(cx + bw / 2, hh, cz - bd / 2 + 0.8f));
                    m.Box(Slot.Hedge, new Vector3(cx - bw / 2, 0, cz + bd / 2 - 0.8f), new Vector3(cx + bw / 2, hh, cz + bd / 2));
                    m.Box(Slot.Hedge, new Vector3(cx - bw / 2, 0, cz - bd / 2), new Vector3(cx - bw / 2 + 0.8f, hh, cz + bd / 2));
                    m.Box(Slot.Hedge, new Vector3(cx + bw / 2 - 0.8f, 0, cz - bd / 2), new Vector3(cx + bw / 2, hh, cz + bd / 2));
                    if (lod < 2)
                    {
                        m.Frustum(Slot.Hedge, new Vector2(cx, cz), 1.1f, 0, 0, 3.4f, 8);
                        if (lod == 0)
                            for (int k = 0; k < 18; k++)
                            {
                                var p = new Vector3(cx + (float)(rnd.NextDouble() - 0.5) * (bw - 3), 0.3f, cz + (float)(rnd.NextDouble() - 0.5) * (bd - 3));
                                var slot = k % 3 == 0 ? Slot.FabricGold : k % 3 == 1 ? Slot.FabricRed : Slot.Pumpkin;
                                m.Blob(slot, p, new Vector3(0.45f, 0.3f, 0.45f), 0, 0, k);
                            }
                    }
                }
            if (lod < 2)
            {
                Fountain(m, Vector3.zero, lod);
                if (lod == 0)
                    for (int i = 0; i < 4; i++)
                    {
                        float a = i * Mathf.PI / 2 + Mathf.PI / 4; var p = new Vector3(Mathf.Cos(a) * 9, 0, Mathf.Sin(a) * 9);
                        m.BoxR(Slot.Wood, p + Vector3.up * 0.45f, new Vector3(2.2f, 0.12f, 0.6f), -a * Mathf.Rad2Deg + 90);
                        m.BoxR(Slot.Trim, p + Vector3.up * 0.2f, new Vector3(1.8f, 0.4f, 0.4f), -a * Mathf.Rad2Deg + 90);
                    }
            }
            return m;
        }

        public static MB Overlook(int lod, float facingYaw)
        {
            var m = new MB();
            int s = lod == 0 ? 32 : 16;
            m.Frustum(Slot.Trim, Vector2.zero, 9.8f, 9.2f, -4, 0.5f, s, false);
            m.Disc(Slot.Flag, Vector2.zero, 9.2f, 0.5f, s, true);
            float yawR = facingYaw * Mathf.Deg2Rad;
            if (lod < 2)
            {
                // balustrade arc facing the view
                int seg = 18;
                for (int i = 0; i <= seg; i++)
                {
                    float a = (Mathf.PI / 2 - yawR) + (i / (float)seg - 0.5f) * Mathf.PI * 1.3f;
                    var p = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * 8.8f + Vector3.up * 0.5f;
                    m.BoxC(Slot.Trim, p + Vector3.up * 0.5f, new Vector3(0.35f, 1.0f, 0.35f));
                    if (i < seg)
                    {
                        float a2 = (Mathf.PI / 2 - yawR) + ((i + 1) / (float)seg - 0.5f) * Mathf.PI * 1.3f;
                        var p2 = new Vector3(Mathf.Cos(a2), 0, Mathf.Sin(a2)) * 8.8f + Vector3.up * 0.5f;
                        m.Beam(Slot.Trim, p + Vector3.up * 1.05f, p2 + Vector3.up * 1.05f, 0.5f, 0.18f);
                    }
                }
                // map lectern behind the viewing position
                var back = -new Vector3(Mathf.Sin(yawR), 0, Mathf.Cos(yawR));
                var lp = back * 2.0f + Vector3.up * 0.5f;
                m.BoxC(Slot.Trim, lp + Vector3.up * 0.5f, new Vector3(0.6f, 1.0f, 0.6f));
                LampPost(m, back * 6 + Vector3.Cross(Vector3.up, back) * 5 + Vector3.up * 0.5f, 3.2f);
                LampPost(m, back * 6 - Vector3.Cross(Vector3.up, back) * 5 + Vector3.up * 0.5f, 3.2f);
            }
            return m;
        }
    }
}

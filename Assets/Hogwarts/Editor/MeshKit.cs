using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Hogwarts.EditorTools
{
    /// <summary>Material slots shared by every generated mesh. One shared material per slot keeps
    /// the whole environment to a handful of SRP-batcher friendly materials.</summary>
    public enum Slot
    {
        Wall, Trim, Roof, Window, Wood, WoodDark, Metal, Gold, Glass, Flag, Grass, Clock,
        FabricRed, FabricGold, FabricBlue, FabricGreen, Bark, PineLeaf, OakLeaf, Rock, Gravel, Pumpkin, Hedge, MapBoard, Lantern, WaterSimple, Pitch
    }

    /// <summary>Procedural mesh builder: flat-shaded architectural faces with world-scale UVs,
    /// one sub-mesh per material slot.</summary>
    public class MB
    {
        public static readonly Dictionary<Slot, float> Tile = new Dictionary<Slot, float>
        {
            { Slot.Wall, 4f }, { Slot.Trim, 2f }, { Slot.Roof, 3f }, { Slot.Wood, 2f }, { Slot.WoodDark, 2f },
            { Slot.Flag, 6f }, { Slot.Grass, 6f }, { Slot.Glass, 2f }, { Slot.Bark, 2f }, { Slot.PineLeaf, 3f },
            { Slot.OakLeaf, 3f }, { Slot.Rock, 6f }, { Slot.Gravel, 4f }, { Slot.Hedge, 2f }, { Slot.Pitch, 30f }
        };

        readonly List<Vector3> v = new List<Vector3>();
        readonly List<Vector3> n = new List<Vector3>();
        readonly List<Vector2> uv = new List<Vector2>();
        readonly Dictionary<Slot, List<int>> tris = new Dictionary<Slot, List<int>>();
        public Matrix4x4 M = Matrix4x4.identity; // optional transform applied to added geometry

        public int VertexCount => v.Count;

        List<int> T(Slot s)
        {
            if (!tris.TryGetValue(s, out var l)) { l = new List<int>(); tris[s] = l; }
            return l;
        }

        static float TileOf(Slot s) => Tile.TryGetValue(s, out var t) ? t : 1f;

        Vector3 P(Vector3 p) => M.MultiplyPoint3x4(p);
        Vector3 N(Vector3 d) => M.MultiplyVector(d).normalized;

        static void Basis(Vector3 nrm, out Vector3 u, out Vector3 w)
        {
            if (Mathf.Abs(nrm.y) > 0.9f) { u = Vector3.right; w = Vector3.forward; return; }
            u = Vector3.Cross(Vector3.up, nrm).normalized;
            if (u.sqrMagnitude < 1e-4f) u = Vector3.right;
            w = Vector3.Cross(nrm, u).normalized;
            if (w.y < 0) w = -w;
        }

        /// <summary>Polygon (convex, ordered) facing roughly toward hint normal. Planar world UVs.</summary>
        public void Poly(Slot s, Vector3[] pts, Vector3? hint = null, Vector2[] uvs = null)
        {
            var wp = new Vector3[pts.Length];
            for (int i = 0; i < pts.Length; i++) wp[i] = P(pts[i]);
            Vector3 nrm = Vector3.zero;
            for (int i = 1; i < wp.Length - 1; i++) nrm += Vector3.Cross(wp[i] - wp[0], wp[i + 1] - wp[0]);
            if (nrm.sqrMagnitude < 1e-10f) return;
            nrm.Normalize();
            bool flip = false;
            if (hint.HasValue)
            {
                var h = N(hint.Value);
                if (Vector3.Dot(nrm, h) < 0) { flip = true; nrm = -nrm; }
            }
            Basis(nrm, out var bu, out var bw);
            float tile = TileOf(s);
            int start = v.Count;
            for (int i = 0; i < wp.Length; i++)
            {
                v.Add(wp[i]); n.Add(nrm);
                uv.Add(uvs != null ? uvs[i] : new Vector2(Vector3.Dot(wp[i], bu) / tile, Vector3.Dot(wp[i], bw) / tile));
            }
            var t = T(s);
            for (int i = 1; i < wp.Length - 1; i++)
            {
                if (!flip) { t.Add(start); t.Add(start + i); t.Add(start + i + 1); }
                else { t.Add(start); t.Add(start + i + 1); t.Add(start + i); }
            }
        }

        public void Quad(Slot s, Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3? hint = null, Vector2[] uvs = null)
            => Poly(s, new[] { a, b, c, d }, hint, uvs);

        public void Tri(Slot s, Vector3 a, Vector3 b, Vector3 c, Vector3? hint = null)
            => Poly(s, new[] { a, b, c }, hint);

        /// <summary>Smooth-shaded quad strip vertex helper (explicit normals / uvs).</summary>
        public void QuadSmooth(Slot s, Vector3 a, Vector3 b, Vector3 c, Vector3 d,
            Vector3 na, Vector3 nb, Vector3 nc, Vector3 nd, Vector2 ua, Vector2 ub, Vector2 uc, Vector2 ud)
        {
            int st = v.Count;
            v.Add(P(a)); v.Add(P(b)); v.Add(P(c)); v.Add(P(d));
            n.Add(N(na)); n.Add(N(nb)); n.Add(N(nc)); n.Add(N(nd));
            uv.Add(ua); uv.Add(ub); uv.Add(uc); uv.Add(ud);
            var face = Vector3.Cross(v[st + 1] - v[st], v[st + 2] - v[st]);
            var avg = n[st] + n[st + 1] + n[st + 2] + n[st + 3];
            var t = T(s);
            if (face.sqrMagnitude < 1e-12f)
            {
                face = Vector3.Cross(v[st + 2] - v[st], v[st + 3] - v[st]);
            }
            if (Vector3.Dot(face, avg) >= 0) { t.Add(st); t.Add(st + 1); t.Add(st + 2); t.Add(st); t.Add(st + 2); t.Add(st + 3); }
            else { t.Add(st); t.Add(st + 2); t.Add(st + 1); t.Add(st); t.Add(st + 3); t.Add(st + 2); }
        }

        // ------------------------------------------------------------------ primitives
        public void Box(Slot s, Vector3 min, Vector3 max, bool top = true, bool bottom = false)
        {
            Vector3 a = new Vector3(min.x, min.y, min.z), b = new Vector3(max.x, min.y, min.z),
                c = new Vector3(max.x, min.y, max.z), d = new Vector3(min.x, min.y, max.z);
            Vector3 e = new Vector3(min.x, max.y, min.z), f = new Vector3(max.x, max.y, min.z),
                g = new Vector3(max.x, max.y, max.z), h = new Vector3(min.x, max.y, max.z);
            Quad(s, a, b, f, e, Vector3.back);
            Quad(s, b, c, g, f, Vector3.right);
            Quad(s, c, d, h, g, Vector3.forward);
            Quad(s, d, a, e, h, Vector3.left);
            if (top) Quad(s, e, f, g, h, Vector3.up);
            if (bottom) Quad(s, a, b, c, d, Vector3.down);
        }

        public void BoxC(Slot s, Vector3 c, Vector3 size, bool top = true, bool bottom = false)
            => Box(s, c - size * 0.5f, c + size * 0.5f, top, bottom);

        /// <summary>Oriented box: centre, size, yaw degrees.</summary>
        public void BoxR(Slot s, Vector3 c, Vector3 size, float yaw, bool top = true)
        {
            var old = M;
            M = old * Matrix4x4.TRS(c, Quaternion.Euler(0, yaw, 0), Vector3.one);
            Box(s, -size * 0.5f, size * 0.5f, top);
            M = old;
        }

        /// <summary>Frustum / cylinder / cone around vertical axis.</summary>
        public void Frustum(Slot s, Vector2 c, float r0, float r1, float y0, float y1, int segs,
            bool capTop = false, bool capBottom = false, float uTile = -1, float startAngle = 0)
        {
            float tile = uTile > 0 ? uTile : TileOf(s);
            float slopeLen = Mathf.Sqrt((r0 - r1) * (r0 - r1) + (y1 - y0) * (y1 - y0));
            float ny = (r0 - r1) / Mathf.Max(slopeLen, 1e-4f);
            float nxz = (y1 - y0) / Mathf.Max(slopeLen, 1e-4f);
            float circ = 2 * Mathf.PI * Mathf.Max(r0, r1);
            int uRep = Mathf.Max(1, Mathf.RoundToInt(circ / tile));
            for (int i = 0; i < segs; i++)
            {
                float a0 = startAngle + i * Mathf.PI * 2 / segs, a1 = startAngle + (i + 1) * Mathf.PI * 2 / segs;
                Vector3 d0 = new Vector3(Mathf.Cos(a0), 0, Mathf.Sin(a0)), d1 = new Vector3(Mathf.Cos(a1), 0, Mathf.Sin(a1));
                Vector3 p00 = new Vector3(c.x, y0, c.y) + d0 * r0, p10 = new Vector3(c.x, y0, c.y) + d1 * r0;
                Vector3 p01 = new Vector3(c.x, y1, c.y) + d0 * r1, p11 = new Vector3(c.x, y1, c.y) + d1 * r1;
                Vector3 n0 = d0 * nxz + Vector3.up * ny, n1 = d1 * nxz + Vector3.up * ny;
                float u0 = (float)i / segs * uRep, u1 = (float)(i + 1) / segs * uRep;
                float v0 = 0, v1 = slopeLen / tile;
                v0 += y0 / tile; v1 += y0 / tile;
                if (r1 < 1e-3f)
                {
                    // cone tip: single triangle (use quad helper with degenerate top)
                    Poly(s, new[] { p00, p10, p11 }, (n0 + n1) * 0.5f, new[] { new Vector2(u0, v0), new Vector2(u1, v0), new Vector2((u0 + u1) * 0.5f, v1) });
                }
                else
                    QuadSmooth(s, p00, p10, p11, p01, n0, n1, n1, n0, new Vector2(u0, v0), new Vector2(u1, v0), new Vector2(u1, v1), new Vector2(u0, v1));
            }
            if (capTop && r1 > 1e-3f) Disc(s, c, r1, y1, segs, true, startAngle);
            if (capBottom && r0 > 1e-3f) Disc(s, c, r0, y0, segs, false, startAngle);
        }

        public void Cyl(Slot s, Vector2 c, float r, float y0, float y1, int segs, bool capTop = false, float startAngle = 0)
            => Frustum(s, c, r, r, y0, y1, segs, capTop, false, -1, startAngle);

        public void Disc(Slot s, Vector2 c, float r, float y, int segs, bool up, float startAngle = 0)
        {
            var pts = new Vector3[segs];
            for (int i = 0; i < segs; i++)
            {
                float a = startAngle + i * Mathf.PI * 2 / segs;
                pts[i] = new Vector3(c.x + Mathf.Cos(a) * r, y, c.y + Mathf.Sin(a) * r);
            }
            Poly(s, pts, up ? Vector3.up : Vector3.down);
        }

        /// <summary>Vertical disc (e.g. clock face) at centre facing normal.</summary>
        public void VDisc(Slot s, Vector3 c, Vector3 nrm, float r, int segs)
        {
            Vector3 right = Vector3.Cross(Vector3.up, nrm).normalized;
            var pts = new Vector3[segs]; var uvs = new Vector2[segs];
            for (int i = 0; i < segs; i++)
            {
                float a = i * Mathf.PI * 2 / segs;
                pts[i] = c + (right * Mathf.Cos(a) + Vector3.up * Mathf.Sin(a)) * r;
                uvs[i] = new Vector2(0.5f - Mathf.Cos(a) * 0.5f, 0.5f + Mathf.Sin(a) * 0.5f);
            }
            Poly(s, pts, nrm, uvs);
        }

        /// <summary>Square pyramid / spire with optional octagonal base.</summary>
        public void Pyramid(Slot s, Vector3 c, float hx, float hz, float height)
        {
            Vector3 a = c + new Vector3(-hx, 0, -hz), b = c + new Vector3(hx, 0, -hz), cc = c + new Vector3(hx, 0, hz), d = c + new Vector3(-hx, 0, hz);
            Vector3 apex = c + Vector3.up * height;
            Tri(s, a, b, apex, Vector3.back + Vector3.up * 0.3f);
            Tri(s, b, cc, apex, Vector3.right + Vector3.up * 0.3f);
            Tri(s, cc, d, apex, Vector3.forward + Vector3.up * 0.3f);
            Tri(s, d, a, apex, Vector3.left + Vector3.up * 0.3f);
        }

        /// <summary>Gable roof over an axis-aligned rectangle. Gable ends get gableSlot.</summary>
        public void Gable(Slot roof, Slot gable, float x0, float x1, float z0, float z1, float y0, float ridge, bool alongX, float overhang = 0.5f)
        {
            if (alongX)
            {
                float zm = (z0 + z1) * 0.5f;
                Vector3 a = new Vector3(x0 - overhang, y0 - 0.3f, z0 - overhang), b = new Vector3(x1 + overhang, y0 - 0.3f, z0 - overhang);
                Vector3 c = new Vector3(x1 + overhang, y0 + ridge, zm), d = new Vector3(x0 - overhang, y0 + ridge, zm);
                Vector3 e = new Vector3(x1 + overhang, y0 - 0.3f, z1 + overhang), f = new Vector3(x0 - overhang, y0 - 0.3f, z1 + overhang);
                Quad(roof, a, b, c, d, new Vector3(0, 1, -1));
                Quad(roof, e, f, d, c, new Vector3(0, 1, 1));
                // underside of eaves
                Quad(roof, a, b, b + Vector3.forward * overhang, a + Vector3.forward * overhang, Vector3.down);
                Quad(roof, e, f, f + Vector3.back * overhang, e + Vector3.back * overhang, Vector3.down);
                Tri(gable, new Vector3(x0, y0, z0), new Vector3(x0, y0, z1), new Vector3(x0, y0 + ridge - 0.2f, zm), Vector3.left);
                Tri(gable, new Vector3(x1, y0, z0), new Vector3(x1, y0, z1), new Vector3(x1, y0 + ridge - 0.2f, zm), Vector3.right);
            }
            else
            {
                float xm = (x0 + x1) * 0.5f;
                Vector3 a = new Vector3(x0 - overhang, y0 - 0.3f, z1 + overhang), b = new Vector3(x0 - overhang, y0 - 0.3f, z0 - overhang);
                Vector3 c = new Vector3(xm, y0 + ridge, z0 - overhang), d = new Vector3(xm, y0 + ridge, z1 + overhang);
                Vector3 e = new Vector3(x1 + overhang, y0 - 0.3f, z0 - overhang), f = new Vector3(x1 + overhang, y0 - 0.3f, z1 + overhang);
                Quad(roof, a, b, c, d, new Vector3(-1, 1, 0));
                Quad(roof, e, f, d, c, new Vector3(1, 1, 0));
                Quad(roof, a, b, b + Vector3.right * overhang, a + Vector3.right * overhang, Vector3.down);
                Quad(roof, e, f, f + Vector3.left * overhang, e + Vector3.left * overhang, Vector3.down);
                Tri(gable, new Vector3(x0, y0, z0), new Vector3(x1, y0, z0), new Vector3(xm, y0 + ridge - 0.2f, z0), Vector3.back);
                Tri(gable, new Vector3(x0, y0, z1), new Vector3(x1, y0, z1), new Vector3(xm, y0 + ridge - 0.2f, z1), Vector3.forward);
            }
        }

        /// <summary>Hip roof over a rectangle.</summary>
        public void Hip(Slot roof, float x0, float x1, float z0, float z1, float y0, float ridge, float overhang = 0.5f)
        {
            x0 -= overhang; x1 += overhang; z0 -= overhang; z1 += overhang; y0 -= 0.3f;
            float w = x1 - x0, d = z1 - z0;
            float inset = Mathf.Min(w, d) * 0.5f;
            Vector3 a = new Vector3(x0, y0, z0), b = new Vector3(x1, y0, z0), c = new Vector3(x1, y0, z1), e = new Vector3(x0, y0, z1);
            Vector3 r0, r1;
            if (w >= d) { r0 = new Vector3(x0 + inset, y0 + ridge, (z0 + z1) / 2); r1 = new Vector3(x1 - inset, y0 + ridge, (z0 + z1) / 2); }
            else { r0 = new Vector3((x0 + x1) / 2, y0 + ridge, z0 + inset); r1 = new Vector3((x0 + x1) / 2, y0 + ridge, z1 - inset); }
            if (w >= d)
            {
                Quad(roof, a, b, r1, r0, new Vector3(0, 1, -1));
                Quad(roof, c, e, r0, r1, new Vector3(0, 1, 1));
                Tri(roof, e, a, r0, new Vector3(-1, 1, 0));
                Tri(roof, b, c, r1, new Vector3(1, 1, 0));
            }
            else
            {
                Quad(roof, e, a, r0, r1, new Vector3(-1, 1, 0));
                Quad(roof, b, c, r1, r0, new Vector3(1, 1, 0));
                Tri(roof, a, b, r0, new Vector3(0, 1, -1));
                Tri(roof, c, e, r1, new Vector3(0, 1, 1));
            }
        }

        /// <summary>Row of merlons (battlements) between p0 and p1 on top of a wall at height y.</summary>
        public void Merlons(Slot s, Vector3 p0, Vector3 p1, float thick, float h = 1.4f, float mw = 1.2f, float gap = 1.0f)
        {
            Vector3 dir = p1 - p0; float len = dir.magnitude; dir /= len;
            float yaw = Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg;
            int count = Mathf.Max(1, Mathf.FloorToInt((len + gap) / (mw + gap)));
            float used = count * mw + (count - 1) * gap;
            float st = (len - used) * 0.5f + mw * 0.5f;
            for (int i = 0; i < count; i++)
            {
                Vector3 c = p0 + dir * (st + i * (mw + gap)) + Vector3.up * h * 0.5f;
                BoxR(s, c, new Vector3(thick, h, mw), yaw);
            }
        }

        /// <summary>Glowing window with pointed arch on a vertical face.</summary>
        public void Window(Vector3 c, Vector3 nrm, float w, float h, bool frame, bool arch = true)
        {
            nrm.y = 0; nrm.Normalize();
            Vector3 right = Vector3.Cross(Vector3.up, nrm).normalized;
            Vector3 o = c + nrm * 0.05f;
            float ah = arch ? Mathf.Min(w * 0.75f, h * 0.35f) : 0;
            float hh = h * 0.5f;
            var pts = new List<Vector3> { o - right * w / 2 - Vector3.up * hh, o + right * w / 2 - Vector3.up * hh, o + right * w / 2 + Vector3.up * (hh - ah) };
            var uvs = new List<Vector2> { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, (h - ah) / h) };
            if (arch) { pts.Add(o + Vector3.up * hh); uvs.Add(new Vector2(0.5f, 1)); }
            pts.Add(o - right * w / 2 + Vector3.up * (hh - ah)); uvs.Add(new Vector2(0, (h - ah) / h));
            Poly(Slot.Window, pts.ToArray(), nrm, uvs.ToArray());
            if (!frame) return;
            float t = 0.22f, dep = 0.35f;
            Vector3 fo = c + nrm * (dep * 0.5f);
            float yaw = Mathf.Atan2(nrm.x, nrm.z) * Mathf.Rad2Deg;
            BoxR(Slot.Trim, fo - Vector3.up * (hh + t * 0.5f), new Vector3(w + t * 3, t * 1.3f, dep + 0.15f), yaw); // sill
            BoxR(Slot.Trim, fo - right * (w / 2 + t / 2) - Vector3.up * (ah * 0.5f), new Vector3(t, h - ah, dep), yaw);
            BoxR(Slot.Trim, fo + right * (w / 2 + t / 2) - Vector3.up * (ah * 0.5f), new Vector3(t, h - ah, dep), yaw);
            if (arch)
            {
                // two sloped hood stones forming the pointed arch
                Vector3 l0 = fo - right * (w / 2 + t / 2) + Vector3.up * (hh - ah), top = fo + Vector3.up * (hh + t * 0.6f);
                Vector3 r0 = fo + right * (w / 2 + t / 2) + Vector3.up * (hh - ah);
                Beam(Slot.Trim, l0, top, t, dep);
                Beam(Slot.Trim, r0, top, t, dep);
            }
            else BoxR(Slot.Trim, fo + Vector3.up * (hh + t * 0.5f), new Vector3(w + t * 2, t, dep), yaw);
        }

        /// <summary>Square-section beam between two points.</summary>
        public void Beam(Slot s, Vector3 a, Vector3 b, float w, float d)
        {
            Vector3 dir = b - a; float len = dir.magnitude;
            if (len < 1e-4f) return;
            var old = M;
            M = old * Matrix4x4.TRS((a + b) * 0.5f, Quaternion.LookRotation(dir / len, Mathf.Abs(dir.y / len) > 0.99f ? Vector3.forward : Vector3.up), Vector3.one);
            Box(s, new Vector3(-w / 2, -d / 2, -len / 2), new Vector3(w / 2, d / 2, len / 2), true, true);
            M = old;
        }

        /// <summary>Low-poly sphere-ish blob (octahedron subdivided once), smooth normals.</summary>
        public void Blob(Slot s, Vector3 c, Vector3 r, int detail = 1, float jitter = 0, int seed = 0)
        {
            var verts = new List<Vector3> { Vector3.up, Vector3.down, Vector3.left, Vector3.right, Vector3.forward, Vector3.back };
            var faces = new List<int[]> { new[] { 0, 4, 3 }, new[] { 0, 3, 5 }, new[] { 0, 5, 2 }, new[] { 0, 2, 4 }, new[] { 1, 3, 4 }, new[] { 1, 5, 3 }, new[] { 1, 2, 5 }, new[] { 1, 4, 2 } };
            for (int k = 0; k < detail; k++)
            {
                var nf = new List<int[]>(); var cache = new Dictionary<long, int>();
                int Mid(int a, int b)
                {
                    long key = a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
                    if (cache.TryGetValue(key, out int idx)) return idx;
                    verts.Add((verts[a] + verts[b]).normalized); cache[key] = verts.Count - 1; return verts.Count - 1;
                }
                foreach (var f in faces)
                {
                    int ab = Mid(f[0], f[1]), bc = Mid(f[1], f[2]), ca = Mid(f[2], f[0]);
                    nf.Add(new[] { f[0], ab, ca }); nf.Add(new[] { f[1], bc, ab }); nf.Add(new[] { f[2], ca, bc }); nf.Add(new[] { ab, bc, ca });
                }
                faces = nf;
            }
            var rnd = new System.Random(seed);
            var disp = new Vector3[verts.Count];
            for (int i = 0; i < verts.Count; i++)
            {
                float j = 1 + (float)(rnd.NextDouble() * 2 - 1) * jitter;
                disp[i] = c + Vector3.Scale(verts[i] * j, r);
            }
            float tile = TileOf(s);
            int st = v.Count;
            for (int i = 0; i < verts.Count; i++)
            {
                v.Add(P(disp[i])); n.Add(N(Vector3.Scale(verts[i], new Vector3(1 / r.x, 1 / r.y, 1 / r.z))));
                uv.Add(new Vector2((disp[i].x + disp[i].z) / tile, disp[i].y / tile));
            }
            var t = T(s);
            foreach (var f in faces)
            {
                var a = disp[f[0]]; var b = disp[f[1]]; var cc = disp[f[2]];
                var fn = Vector3.Cross(b - a, cc - a);
                if (Vector3.Dot(fn, (a + b + cc) / 3 - c) >= 0) { t.Add(st + f[0]); t.Add(st + f[1]); t.Add(st + f[2]); }
                else { t.Add(st + f[0]); t.Add(st + f[2]); t.Add(st + f[1]); }
            }
        }

        /// <summary>Appends an indexed, smooth-shaded triangle list (positions/normals go through the current transform).</summary>
        public void Raw(Slot s, IList<Vector3> verts, IList<Vector3> norms, IList<Vector2> uvs, IList<int> idx)
        {
            int off = v.Count;
            for (int i = 0; i < verts.Count; i++) { v.Add(P(verts[i])); n.Add(N(norms[i])); uv.Add(uvs[i]); }
            var t = T(s);
            foreach (var i in idx) t.Add(i + off);
        }

        public void Append(MB other)
        {
            int off = v.Count;
            v.AddRange(other.v); n.AddRange(other.n); uv.AddRange(other.uv);
            foreach (var kv in other.tris) { var t = T(kv.Key); foreach (var i in kv.Value) t.Add(i + off); }
        }

        public bool Empty => v.Count == 0;

        public Mesh ToMesh(string name, out Slot[] slots)
        {
            var m = new Mesh { name = name };
            if (v.Count > 65000) m.indexFormat = IndexFormat.UInt32;
            m.SetVertices(v); m.SetNormals(n); m.SetUVs(0, uv);
            var keys = new List<Slot>(tris.Keys); keys.Sort();
            m.subMeshCount = keys.Count;
            for (int i = 0; i < keys.Count; i++) m.SetTriangles(tris[keys[i]], i, false);
            m.RecalculateBounds();
            m.RecalculateTangents();
            m.UploadMeshData(false);
            slots = keys.ToArray();
            return m;
        }
    }
}

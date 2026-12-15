using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Hogwarts.EditorTools
{
    /// <summary>Trees (3 LODs each, solid geometry: no alpha-tested leaves), distant mountain ring
    /// and the lake surface mesh.</summary>
    public static class NatureKit
    {
        // type 0 pine, 1 oak, 2 fir, 3 bush
        public static MB Tree(int type, int lod)
        {
            var m = new MB();
            var rnd = new System.Random(type * 17 + 3);
            switch (type)
            {
                case 0: // pine: 14 m
                {
                    if (lod < 2) m.Frustum(Slot.Bark, Vector2.zero, 0.38f, 0.12f, -0.5f, 6f, lod == 0 ? 6 : 4);
                    int layers = lod == 0 ? 4 : lod == 1 ? 2 : 1;
                    int segs = lod == 0 ? 8 : lod == 1 ? 6 : 5;
                    for (int i = 0; i < layers; i++)
                    {
                        float t = layers == 1 ? 0 : i / (float)(layers - 1);
                        float y0 = Mathf.Lerp(2.6f, 8.6f, t), r = Mathf.Lerp(3.4f, 1.6f, t);
                        float y1 = layers == 1 ? 14.5f : y0 + Mathf.Lerp(6.0f, 5.6f, t);
                        if (layers == 1) r = 3.2f;
                        m.Frustum(Slot.PineLeaf, Vector2.zero, r, 0, y0, y1, segs, false, false, -1, i * 0.7f);
                        if (lod == 0) m.Disc(Slot.PineLeaf, Vector2.zero, r, y0, segs, false, i * 0.7f);
                    }
                    break;
                }
                case 2: // fir: tall, dark, narrow, 22 m
                {
                    if (lod < 2) m.Frustum(Slot.Bark, Vector2.zero, 0.45f, 0.12f, -0.5f, 8f, lod == 0 ? 6 : 4);
                    int layers = lod == 0 ? 6 : lod == 1 ? 3 : 1;
                    int segs = lod == 0 ? 7 : lod == 1 ? 6 : 4;
                    for (int i = 0; i < layers; i++)
                    {
                        float t = layers == 1 ? 0 : i / (float)(layers - 1);
                        float y0 = Mathf.Lerp(3.0f, 15.0f, t), r = Mathf.Lerp(3.0f, 1.2f, t);
                        float y1 = layers == 1 ? 22.5f : y0 + Mathf.Lerp(6.0f, 7.0f, t);
                        if (layers == 1) { y0 = 2.5f; r = 2.8f; }
                        m.Frustum(Slot.PineLeaf, Vector2.zero, r, 0, y0, y1, segs, false, false, -1, i * 0.9f);
                    }
                    break;
                }
                case 1: // broadleaf oak, 12 m
                {
                    if (lod < 2)
                    {
                        m.Frustum(Slot.Bark, Vector2.zero, 0.65f, 0.38f, -0.5f, 5.5f, lod == 0 ? 7 : 5);
                        if (lod == 0)
                        {
                            m.Beam(Slot.Bark, new Vector3(0, 4.5f, 0), new Vector3(2.2f, 7.2f, 0.6f), 0.35f, 0.35f);
                            m.Beam(Slot.Bark, new Vector3(0, 4.8f, 0), new Vector3(-1.8f, 7.4f, -1.2f), 0.32f, 0.32f);
                        }
                    }
                    if (lod == 0)
                    {
                        m.Blob(Slot.OakLeaf, new Vector3(0, 8.4f, 0), new Vector3(4.2f, 3.4f, 4.2f), 1, 0.12f, 1);
                        m.Blob(Slot.OakLeaf, new Vector3(2.4f, 7.6f, 0.8f), new Vector3(2.8f, 2.4f, 2.8f), 1, 0.15f, 2);
                        m.Blob(Slot.OakLeaf, new Vector3(-2.2f, 7.8f, -1.2f), new Vector3(2.8f, 2.5f, 2.8f), 1, 0.15f, 3);
                        m.Blob(Slot.OakLeaf, new Vector3(0.6f, 10.4f, -0.6f), new Vector3(2.8f, 2.2f, 2.8f), 1, 0.15f, 4);
                        m.Blob(Slot.OakLeaf, new Vector3(-0.8f, 7.4f, 2.4f), new Vector3(2.5f, 2.2f, 2.5f), 1, 0.15f, 5);
                    }
                    else if (lod == 1)
                    {
                        m.Blob(Slot.OakLeaf, new Vector3(0, 8.4f, 0), new Vector3(4.6f, 3.6f, 4.6f), 1, 0.12f, 1);
                        m.Blob(Slot.OakLeaf, new Vector3(1.4f, 10.0f, -0.4f), new Vector3(3.0f, 2.4f, 3.0f), 1, 0.12f, 2);
                    }
                    else m.Blob(Slot.OakLeaf, new Vector3(0, 7.6f, 0), new Vector3(4.6f, 4.4f, 4.6f), 1, 0.08f, 1);
                    break;
                }
                default: // bush
                {
                    if (lod == 0)
                    {
                        m.Blob(Slot.OakLeaf, new Vector3(0, 0.9f, 0), new Vector3(1.6f, 1.2f, 1.6f), 1, 0.15f, 7);
                        m.Blob(Slot.OakLeaf, new Vector3(1.1f, 0.7f, 0.4f), new Vector3(1.1f, 0.9f, 1.1f), 1, 0.15f, 8);
                        m.Blob(Slot.OakLeaf, new Vector3(-0.9f, 0.7f, -0.5f), new Vector3(1.1f, 0.9f, 1.1f), 1, 0.15f, 9);
                    }
                    else m.Blob(Slot.OakLeaf, new Vector3(0, 0.8f, 0), new Vector3(2.0f, 1.3f, 2.0f), 1, 0.1f, 7);
                    break;
                }
            }
            return m;
        }

        /// <summary>Distant mountain ring beyond the terrain, vertex coloured (rock → snow).</summary>
        /// <summary>Ground-cover tuft for terrain detail instancing: 9 bent, tapering blades (~50 tris).
        /// Normals point up so blades shade like the ground they grow from; the material renders both faces.</summary>
        public static Mesh GrassTuft(int seed)
        {
            var rnd = new System.Random(seed);
            float R() => (float)rnd.NextDouble();
            var v = new List<Vector3>(); var uv = new List<Vector2>(); var t = new List<int>();
            const int segs = 3;
            for (int b = 0; b < 11; b++)
            {
                float ang = R() * Mathf.PI * 2, rad = R() * 0.22f;
                var root = new Vector3(Mathf.Cos(ang) * rad, 0, Mathf.Sin(ang) * rad);
                float face = R() * Mathf.PI * 2;
                var side = new Vector3(Mathf.Cos(face), 0, Mathf.Sin(face));
                var lean = new Vector3(-side.z, 0, side.x) * (0.12f + R() * 0.28f);
                float hgt = 0.16f + R() * 0.26f, wid = 0.028f + R() * 0.02f;
                int start = v.Count;
                for (int k = 0; k <= segs; k++)
                {
                    float f = k / (float)segs;
                    var c = root + Vector3.up * hgt * f + lean * f * f;
                    float w = wid * (1 - f * 0.92f);
                    v.Add(c - side * w); uv.Add(new Vector2(0.2f + b * 0.07f, f));
                    v.Add(c + side * w); uv.Add(new Vector2(0.24f + b * 0.07f, f));
                }
                for (int k = 0; k < segs; k++)
                {
                    int i0 = start + k * 2;
                    t.Add(i0); t.Add(i0 + 2); t.Add(i0 + 1);
                    t.Add(i0 + 1); t.Add(i0 + 2); t.Add(i0 + 3);
                }
            }
            var mesh = new Mesh { name = "GrassTuft" + seed };
            mesh.SetVertices(v); mesh.SetUVs(0, uv); mesh.SetTriangles(t, 0);
            var nrm = new Vector3[v.Count]; for (int i = 0; i < nrm.Length; i++) nrm[i] = Vector3.up;
            mesh.normals = nrm;
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            return mesh;
        }

        static float P3(Vector3 p) => (Mathf.PerlinNoise(p.x, p.y) + Mathf.PerlinNoise(p.y + 31.7f, p.z) + Mathf.PerlinNoise(p.z + 7.3f, p.x + 13.1f)) / 1.5f - 1f;

        /// <summary>Weathered boulder / crag block: subdivided icosphere displaced by ridged noise with flattened
        /// strata, so it reads as layered rock. Same shape at every LOD (only subdivision changes). Unit-ish size,
        /// scaled at placement. Box-projected UVs in object metres.</summary>
        public static MB Rock(int seed, int lod)
        {
            int sub = lod == 0 ? 3 : lod == 1 ? 2 : 1;
            float t = (1 + Mathf.Sqrt(5)) / 2;
            var verts = new List<Vector3> { new Vector3(-1, t, 0), new Vector3(1, t, 0), new Vector3(-1, -t, 0), new Vector3(1, -t, 0),
                new Vector3(0, -1, t), new Vector3(0, 1, t), new Vector3(0, -1, -t), new Vector3(0, 1, -t),
                new Vector3(t, 0, -1), new Vector3(t, 0, 1), new Vector3(-t, 0, -1), new Vector3(-t, 0, 1) };
            for (int i = 0; i < verts.Count; i++) verts[i] = verts[i].normalized;
            var faces = new List<int> { 0,11,5, 0,5,1, 0,1,7, 0,7,10, 0,10,11, 1,5,9, 5,11,4, 11,10,2, 10,7,6, 7,1,8,
                3,9,4, 3,4,2, 3,2,6, 3,6,8, 3,8,9, 4,9,5, 2,4,11, 6,2,10, 8,6,7, 9,8,1 };
            for (int s = 0; s < sub; s++)
            {
                var cache = new Dictionary<long, int>();
                int Mid(int a, int b)
                {
                    long k = a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
                    if (cache.TryGetValue(k, out int m)) return m;
                    verts.Add(((verts[a] + verts[b]) * 0.5f).normalized);
                    return cache[k] = verts.Count - 1;
                }
                var nf = new List<int>(faces.Count * 4);
                for (int f = 0; f < faces.Count; f += 3)
                {
                    int a = faces[f], b = faces[f + 1], c = faces[f + 2];
                    int ab = Mid(a, b), bc = Mid(b, c), ca = Mid(c, a);
                    nf.AddRange(new[] { a, ab, ca, b, bc, ab, c, ca, bc, ab, bc, ca });
                }
                faces = nf;
            }
            var off = new Vector3(seed * 3.17f, seed * 1.73f, seed * 5.11f);
            // a few random cutting planes give flat, chiselled faces (fractured rock rather than a pebble)
            var prnd = new System.Random(seed * 7919 + 1);
            var cuts = new List<Vector4>();
            for (int c = 0; c < 9; c++)
            {
                var cn = new Vector3((float)prnd.NextDouble() - 0.5f, ((float)prnd.NextDouble() - 0.5f) * 0.6f, (float)prnd.NextDouble() - 0.5f).normalized;
                cuts.Add(new Vector4(cn.x, cn.y, cn.z, 0.62f + (float)prnd.NextDouble() * 0.22f));
            }
            var pos = new List<Vector3>(verts.Count);
            foreach (var d in verts)
            {
                float ridge = 1 - Mathf.Abs(P3(d * 1.3f + off));
                float r = 0.85f + ridge * ridge * 0.3f + P3(d * 3.4f + off * 1.7f) * 0.08f + P3(d * 9f + off) * 0.03f;
                var p = d * r;
                foreach (var c in cuts)
                {
                    var cn = new Vector3(c.x, c.y, c.z);
                    float k = Vector3.Dot(p, cn) - c.w;
                    if (k > 0) p -= cn * k * 0.92f;
                }
                float strata = Mathf.Round(p.y * 7f) / 7f;               // stepped horizontal bedding
                p.y = Mathf.Lerp(p.y, strata, 0.35f);
                if (p.y < -0.3f) p.y = -0.3f + (p.y + 0.3f) * 0.3f;      // flattened base that sits into the ground
                pos.Add(p);
            }
            // faceted shading: split vertices per face so the chiselled planes read crisply
            var fpos = new List<Vector3>(faces.Count); var fnrm = new List<Vector3>(faces.Count); var fuv = new List<Vector2>(faces.Count); var fidx = new List<int>(faces.Count);
            for (int f = 0; f < faces.Count; f += 3)
            {
                Vector3 a = pos[faces[f]], b = pos[faces[f + 1]], c = pos[faces[f + 2]];
                var fn = Vector3.Cross(b - a, c - a);
                if (Vector3.Dot(fn, a + b + c) < 0) { var tmp = b; b = c; c = tmp; fn = -fn; }
                fn.Normalize();
                // soften: blend the face normal with the radial direction a little so lighting isn't too blocky at LOD0
                foreach (var q in new[] { a, b, c })
                {
                    var n = Vector3.Lerp(fn, q.normalized, lod == 0 ? 0.25f : 0.15f).normalized;
                    var pm = q * 4f;
                    float ax = Mathf.Abs(fn.x), ay = Mathf.Abs(fn.y), az = Mathf.Abs(fn.z);
                    fuv.Add(ay > ax && ay > az ? new Vector2(pm.x, pm.z) : ax > az ? new Vector2(pm.z, pm.y) : new Vector2(pm.x, pm.y));
                    fpos.Add(q); fnrm.Add(n); fidx.Add(fidx.Count);
                }
            }
            pos = fpos; faces = fidx;
            var nrm = fnrm;
            var uvs = fuv;
            var mb = new MB();
            mb.Raw(Slot.Rock, pos, nrm, uvs, faces);
            return mb;
        }

        public static Mesh MountainRing()
        {
            int rings = 26, segs = 160;
            float r0 = 1350, r1 = 5200;
            var v = new List<Vector3>(); var c = new List<Color>(); var t = new List<int>();
            var heights = new float[rings + 1, segs];
            for (int i = 0; i <= rings; i++)
            {
                float rt = i / (float)rings;
                float r = Mathf.Lerp(r0, r1, Mathf.Pow(rt, 1.2f));
                for (int j = 0; j < segs; j++)
                {
                    float a = j * Mathf.PI * 2 / segs;
                    float x = Mathf.Cos(a) * r, z = Mathf.Sin(a) * r;
                    float ridge = 0;
                    float amp = 1, freq = 0.0011f;
                    for (int o = 0; o < 5; o++)
                    {
                        float n = 1 - Mathf.Abs(Mathf.PerlinNoise(x * freq + 100 + o * 13, z * freq + 300) * 2 - 1);
                        ridge += n * n * amp; amp *= 0.5f; freq *= 2.1f;
                    }
                    // Profile must rise steadily away from the valley so its faces always point at a viewer inside it
                    // (a flat shelf above eye height is seen from below and back-face culled, leaving a floating band).
                    // Starts below the terrain's own edge peaks, climbs to a ridge crest at ~2.6 km, then falls away.
                    const float rc = 2600f;
                    float crestH = 380f + ridge * 260f;
                    float h = r < rc
                        ? Mathf.Lerp(140f, crestH, Mathf.Pow((r - r0) / (rc - r0), 0.7f))
                        : Mathf.Lerp(crestH, 220f + ridge * 60f, Mathf.SmoothStep(0, 1, (r - rc) / (r1 - rc)));
                    heights[i, j] = h;
                }
            }
            for (int i = 0; i <= rings; i++)
            {
                float rt = i / (float)rings;
                float r = Mathf.Lerp(r0, r1, Mathf.Pow(rt, 1.2f));
                for (int j = 0; j < segs; j++)
                {
                    float a = j * Mathf.PI * 2 / segs;
                    float h = heights[i, j];
                    v.Add(new Vector3(Mathf.Cos(a) * r, h, Mathf.Sin(a) * r));
                    float snow = Mathf.Clamp01((h - 640 + Mathf.PerlinNoise(j * 0.3f, i * 0.3f) * 60) / 60f);
                    var rock = Color.Lerp(new Color(0.34f, 0.33f, 0.31f), new Color(0.27f, 0.33f, 0.23f), Mathf.Clamp01((480 - h) / 160f));
                    c.Add(Color.Lerp(rock, new Color(0.66f, 0.69f, 0.74f), snow));
                }
            }
            for (int i = 0; i < rings; i++)
                for (int j = 0; j < segs; j++)
                {
                    int a = i * segs + j, b = i * segs + (j + 1) % segs, cc = (i + 1) * segs + (j + 1) % segs, d = (i + 1) * segs + j;
                    t.Add(a); t.Add(d); t.Add(cc); t.Add(a); t.Add(cc); t.Add(b);
                }
            var mesh = new Mesh { name = "DistantMountains", indexFormat = IndexFormat.UInt32 };
            mesh.SetVertices(v); mesh.SetColors(c); mesh.SetTriangles(t, 0);
            mesh.RecalculateNormals();
            // ensure upward facing winding
            var nrm = mesh.normals;
            if (nrm[segs * 5].y < 0) { t.Reverse(); mesh.SetTriangles(t, 0); mesh.RecalculateNormals(); }
            mesh.RecalculateBounds();
            return mesh;
        }

        /// <summary>HD far mountains: same footprint idea as MountainRing, ten times finer, with warped ridges so the skyline is
        /// broken into peaks, shoulders and gullies. One draw call, no shadows.</summary>
        public static Mesh MountainRingHd()
        {
            const int rings = 96, segs = 900; const float r0 = 1330, r1 = 5400;
            float N(float x, float z, float f, float o) => Mathf.PerlinNoise(x * f + 500 + o, z * f + 700 + o * 1.7f) * 2 - 1;
            float H(float x, float z, float r)
            {
                float wx = x + N(x, z, 0.0011f, 5) * 260 + N(x, z, 0.004f, 9) * 60, wz = z + N(x, z, 0.0011f, 55) * 260 + N(x, z, 0.004f, 59) * 60;
                float s = 0, a = 1, f = 0.00085f, prev = 1;
                for (int o = 0; o < 8; o++) { float n = 1 - Mathf.Abs(N(wx, wz, f, 100 + o * 13)); n *= n; s += n * a * prev; prev = Mathf.Clamp01(n * 1.4f); a *= 0.52f; f *= 2.07f; }
                float massif = 0.55f + 0.75f * Mathf.PerlinNoise(x * 0.0006f + 40, z * 0.0006f + 90);
                float rise = Mathf.SmoothStep(0, 1, (r - r0) / 1900f), fall = 1 - 0.75f * Mathf.SmoothStep(0, 1, (r - 3600f) / 1800f);
                return Mathf.Lerp(40f, 130f + s * 430f * massif, rise) * fall;
            }
            var v = new Vector3[(rings + 1) * segs]; var t = new int[rings * segs * 6]; int k = 0;
            for (int i = 0; i <= rings; i++)
            {
                float r = Mathf.Lerp(r0, r1, Mathf.Pow(i / (float)rings, 1.25f));
                for (int j = 0; j < segs; j++) { float a = j * Mathf.PI * 2 / segs, x = Mathf.Cos(a) * r, z = Mathf.Sin(a) * r; v[i * segs + j] = new Vector3(x, H(x, z, r), z); }
            }
            for (int i = 0; i < rings; i++)
                for (int j = 0; j < segs; j++)
                {
                    int a = i * segs + j, b = i * segs + (j + 1) % segs, c = b + segs, d = a + segs;
                    t[k++] = a; t[k++] = b; t[k++] = c; t[k++] = a; t[k++] = c; t[k++] = d;
                }
            var mesh = new Mesh { name = "DistantMountains", indexFormat = IndexFormat.UInt32, vertices = v, triangles = t };
            mesh.RecalculateNormals();
            if (mesh.normals[segs * 5].y < 0) { System.Array.Reverse(t); mesh.triangles = t; mesh.RecalculateNormals(); }
            mesh.RecalculateBounds();
            return mesh;
        }

        /// <summary>Flat lake surface grid (clipped to the lake bounds). Opaque, single material.</summary>
        public static Mesh LakeMesh(Rect bounds, float y, float cell)
        {
            int nx = Mathf.CeilToInt(bounds.width / cell), nz = Mathf.CeilToInt(bounds.height / cell);
            var v = new List<Vector3>(); var uv = new List<Vector2>(); var t = new List<int>(); var n = new List<Vector3>();
            for (int i = 0; i <= nz; i++)
                for (int j = 0; j <= nx; j++)
                {
                    var p = new Vector3(bounds.xMin + j * cell, y, bounds.yMin + i * cell);
                    v.Add(p); uv.Add(new Vector2(p.x, p.z)); n.Add(Vector3.up);
                }
            for (int i = 0; i < nz; i++)
                for (int j = 0; j < nx; j++)
                {
                    int a = i * (nx + 1) + j, b = a + 1, c = a + nx + 2, d = a + nx + 1;
                    t.Add(a); t.Add(d); t.Add(c); t.Add(a); t.Add(c); t.Add(b);
                }
            var mesh = new Mesh { name = "BlackLakeSurface" };
            mesh.SetVertices(v); mesh.SetUVs(0, uv); mesh.SetNormals(n); mesh.SetTriangles(t, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            return mesh;
        }
    }
}

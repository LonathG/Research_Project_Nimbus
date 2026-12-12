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

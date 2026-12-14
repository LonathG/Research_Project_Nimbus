using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Hogwarts
{
    /// <summary>
    /// GPU-instanced ground-cover grass around each camera. Tufts are scattered deterministically per 24 m chunk
    /// from the terrain's meadow splat layer, generated on demand, cached, and drawn with
    /// Graphics.RenderMeshInstanced from the render pipeline's per-camera callback (works for the VR camera,
    /// Scene view and offscreen captures). Density thins out with distance so the far edge doesn't pop.
    /// </summary>
    [ExecuteAlways]
    public class HogwartsGrass : MonoBehaviour
    {
        public Terrain terrain;
        public Mesh[] meshes;
        public Material material;
        [Tooltip("Tufts per square metre on full meadow.")] public float density = 4f;
        [Tooltip("Draw radius in metres.")] public float radius = 75f;
        [Tooltip("Full density inside this radius, thinning to the draw radius.")] public float fullDensityRadius = 35f;
        public int meadowLayer = 0;
        public int forestLayer = 1;

        const float ChunkSize = 24f;
        const int BatchMax = 1023;

        class Chunk { public List<Matrix4x4>[] perMesh; public Bounds bounds; public int lastUsedFrame; }
        readonly Dictionary<long, Chunk> _chunks = new Dictionary<long, Chunk>();
        readonly Plane[] _planes = new Plane[6];

        void OnEnable() { RenderPipelineManager.beginCameraRendering += OnBeginCamera; }
        void OnDisable() { RenderPipelineManager.beginCameraRendering -= OnBeginCamera; _chunks.Clear(); }

        void OnBeginCamera(ScriptableRenderContext ctx, Camera cam)
        {
            if (terrain == null || material == null || meshes == null || meshes.Length == 0) return;
            if (cam.cameraType == CameraType.Preview || cam.cameraType == CameraType.Reflection) return;
            var td = terrain.terrainData;
            if (td == null || td.alphamapLayers <= meadowLayer) return;

            Vector3 cp = cam.transform.position;
            GeometryUtility.CalculateFrustumPlanes(cam.cullingMatrix, _planes);
            int r = Mathf.CeilToInt(radius / ChunkSize);
            int cx = Mathf.FloorToInt(cp.x / ChunkSize), cz = Mathf.FloorToInt(cp.z / ChunkSize);
            int frame = Time.frameCount;
            for (int iz = cz - r; iz <= cz + r; iz++)
                for (int ix = cx - r; ix <= cx + r; ix++)
                {
                    var center = new Vector3((ix + 0.5f) * ChunkSize, cp.y, (iz + 0.5f) * ChunkSize);
                    float d = Vector2.Distance(new Vector2(center.x, center.z), new Vector2(cp.x, cp.z)) - ChunkSize * 0.7f;
                    if (d > radius) continue;
                    long key = ((long)ix << 32) ^ (uint)iz;
                    if (!_chunks.TryGetValue(key, out var ch)) { ch = Build(ix, iz, td); _chunks[key] = ch; }
                    ch.lastUsedFrame = frame;
                    if (ch.perMesh == null || !GeometryUtility.TestPlanesAABB(_planes, ch.bounds)) continue;
                    float keep = d <= fullDensityRadius ? 1f : Mathf.Lerp(1f, 0.3f, (d - fullDensityRadius) / Mathf.Max(1f, radius - fullDensityRadius));
                    var rp = new RenderParams(material)
                    {
                        camera = cam, worldBounds = ch.bounds, shadowCastingMode = ShadowCastingMode.Off,
                        receiveShadows = true, layer = gameObject.layer, lightProbeUsage = LightProbeUsage.Off
                    };
                    for (int m = 0; m < meshes.Length; m++)
                    {
                        var list = ch.perMesh[m];
                        int count = Mathf.RoundToInt(list.Count * keep);
                        for (int start = 0; start < count; start += BatchMax)
                            Graphics.RenderMeshInstanced(rp, meshes[m], 0, list, Mathf.Min(BatchMax, count - start), start);
                    }
                }
            if (_chunks.Count > 400) Trim(frame);
        }

        void Trim(int frame)
        {
            var dead = new List<long>();
            foreach (var kv in _chunks) if (frame - kv.Value.lastUsedFrame > 300) dead.Add(kv.Key);
            foreach (var k in dead) _chunks.Remove(k);
        }

        Chunk Build(int ix, int iz, TerrainData td)
        {
            var ch = new Chunk();
            Vector3 tp = terrain.transform.position, size = td.size;
            float x0 = ix * ChunkSize, z0 = iz * ChunkSize;
            if (x0 + ChunkSize < tp.x || z0 + ChunkSize < tp.z || x0 > tp.x + size.x || z0 > tp.z + size.z) return ch;

            int ares = td.alphamapResolution;
            int ax0 = Mathf.Clamp(Mathf.FloorToInt((x0 - tp.x) / size.x * ares), 0, ares - 1);
            int az0 = Mathf.Clamp(Mathf.FloorToInt((z0 - tp.z) / size.z * ares), 0, ares - 1);
            int ax1 = Mathf.Clamp(Mathf.CeilToInt((x0 + ChunkSize - tp.x) / size.x * ares), ax0 + 1, ares);
            int az1 = Mathf.Clamp(Mathf.CeilToInt((z0 + ChunkSize - tp.z) / size.z * ares), az0 + 1, ares);
            var a = td.GetAlphamaps(ax0, az0, ax1 - ax0, az1 - az0);

            ch.perMesh = new List<Matrix4x4>[meshes.Length];
            for (int m = 0; m < meshes.Length; m++) ch.perMesh[m] = new List<Matrix4x4>();
            var rnd = new System.Random(unchecked(ix * 73856093 ^ iz * 19349663));
            int n = Mathf.RoundToInt(density * ChunkSize * ChunkSize);
            float minY = float.MaxValue, maxY = float.MinValue;
            for (int i = 0; i < n; i++)
            {
                float x = x0 + (float)rnd.NextDouble() * ChunkSize, z = z0 + (float)rnd.NextDouble() * ChunkSize;
                float u = (x - tp.x) / size.x, v = (z - tp.z) / size.z;
                if (u < 0 || v < 0 || u > 1 || v > 1) continue;
                int sx = Mathf.Clamp(Mathf.FloorToInt(u * ares) - ax0, 0, a.GetLength(1) - 1);
                int sz = Mathf.Clamp(Mathf.FloorToInt(v * ares) - az0, 0, a.GetLength(0) - 1);
                float w = a[sz, sx, meadowLayer] + (forestLayer < a.GetLength(2) ? a[sz, sx, forestLayer] * 0.35f : 0);
                float keepP = Mathf.Clamp01((w - 0.4f) * 2.2f);
                if (rnd.NextDouble() > keepP) continue;
                var nrm = td.GetInterpolatedNormal(u, v);
                if (nrm.y < 0.82f) continue;
                float y = td.GetInterpolatedHeight(u, v) + tp.y - 0.03f;
                var up = Vector3.Slerp(Vector3.up, nrm, 0.6f);
                var rot = Quaternion.FromToRotation(Vector3.up, up) * Quaternion.Euler(0, (float)rnd.NextDouble() * 360f, 0);
                float s = 0.8f + (float)rnd.NextDouble() * 0.6f;
                ch.perMesh[rnd.Next(meshes.Length)].Add(Matrix4x4.TRS(new Vector3(x, y, z), rot, new Vector3(s, s * (0.8f + (float)rnd.NextDouble() * 0.5f), s)));
                minY = Mathf.Min(minY, y); maxY = Mathf.Max(maxY, y);
            }
            if (minY > maxY) { minY = maxY = tp.y; }
            ch.bounds = new Bounds(new Vector3(x0 + ChunkSize / 2, (minY + maxY) / 2 + 0.5f, z0 + ChunkSize / 2), new Vector3(ChunkSize + 2, maxY - minY + 3, ChunkSize + 2));
            return ch;
        }
    }
}

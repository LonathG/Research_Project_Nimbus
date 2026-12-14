using UnityEngine;
using UnityEngine.Rendering;

namespace Hogwarts
{
    /// <summary>
    /// A loose flock of dark birds wheeling around the castle towers. Each bird follows its own tilted orbit,
    /// flaps with a 4-frame wing mesh and glides now and then. Drawn with GPU instancing, no GameObjects per bird.
    /// </summary>
    [ExecuteAlways]
    public class HogwartsBirds : MonoBehaviour
    {
        public Material material;
        public int count = 22;
        public float radius = 55f;
        public float height = 115f;
        public float wingSpan = 0.9f;
        public int seed = 7;

        Mesh[] _frames;
        Matrix4x4[][] _batches;
        int[] _batchCount;
        Vector4[] _bird; // radius, height, speed, phase

        void OnEnable()
        {
            _frames = new Mesh[4];
            for (int f = 0; f < 4; f++) _frames[f] = BirdMesh(Mathf.Sin(f / 4f * Mathf.PI * 2) * 0.55f);
            var rnd = new System.Random(seed);
            _bird = new Vector4[count];
            for (int i = 0; i < count; i++)
                _bird[i] = new Vector4(radius * (0.55f + (float)rnd.NextDouble() * 0.7f), height + ((float)rnd.NextDouble() - 0.5f) * 30f,
                    (0.12f + (float)rnd.NextDouble() * 0.08f) * (rnd.NextDouble() < 0.2 ? -1 : 1), (float)rnd.NextDouble() * 100f);
            _batches = new Matrix4x4[4][];
            for (int f = 0; f < 4; f++) _batches[f] = new Matrix4x4[count];
            _batchCount = new int[4];
            RenderPipelineManager.beginCameraRendering += Draw;
        }

        void OnDisable()
        {
            RenderPipelineManager.beginCameraRendering -= Draw;
            if (_frames != null) foreach (var m in _frames) if (m) DestroyImmediate(m);
        }

        static Mesh BirdMesh(float lift)
        {
            // body along +Z, wings along ±X, tips raised/lowered by `lift`
            var v = new[]
            {
                new Vector3(0, 0, 0.35f), new Vector3(0, 0, -0.3f), new Vector3(0.12f, 0, 0.05f), new Vector3(-0.12f, 0, 0.05f),
                new Vector3(0.5f, lift * 0.5f, 0.0f), new Vector3(-0.5f, lift * 0.5f, 0.0f),
                new Vector3(0.95f, lift, -0.12f), new Vector3(-0.95f, lift, -0.12f),
            };
            var t = new[] { 0, 2, 1, 0, 1, 3, 2, 4, 1, 3, 1, 5, 4, 6, 1, 5, 1, 7 };
            var m = new Mesh { name = "Bird", vertices = v, triangles = t, hideFlags = HideFlags.DontSave };
            m.normals = new Vector3[v.Length].Populate(Vector3.up);
            m.RecalculateBounds();
            return m;
        }

        void Draw(ScriptableRenderContext ctx, Camera cam)
        {
            if (material == null || _frames == null || cam.cameraType == CameraType.Preview || cam.cameraType == CameraType.Reflection) return;
            float time = Application.isPlaying ? Time.time : (float)(System.DateTime.Now.TimeOfDay.TotalSeconds % 10000);
            for (int f = 0; f < 4; f++) _batchCount[f] = 0;
            Vector3 c = transform.position;
            for (int i = 0; i < count; i++)
            {
                var b = _bird[i];
                float a = b.w + time * b.z;
                float tilt = Mathf.Sin(a * 0.7f + i) * 0.25f;
                var p = c + new Vector3(Mathf.Cos(a) * b.x, b.y - c.y + Mathf.Sin(a * 1.3f + i) * 6f, Mathf.Sin(a) * b.x);
                var tangent = new Vector3(-Mathf.Sin(a), tilt * 0.3f, Mathf.Cos(a)) * Mathf.Sign(b.z);
                var rot = Quaternion.LookRotation(tangent, Vector3.up) * Quaternion.Euler(0, 0, 18f * Mathf.Sign(b.z));
                float flapPhase = time * 6.5f + i * 1.7f;
                bool glide = Mathf.Sin(time * 0.6f + i) > 0.35f;
                int frame = glide ? 1 : ((int)Mathf.Floor(flapPhase) & 3);
                _batches[frame][_batchCount[frame]++] = Matrix4x4.TRS(p, rot, Vector3.one * wingSpan);
            }
            var rp = new RenderParams(material) { camera = cam, shadowCastingMode = ShadowCastingMode.Off, receiveShadows = false, layer = gameObject.layer,
                worldBounds = new Bounds(c + Vector3.up * (height - c.y), Vector3.one * (radius * 3 + 80)) };
            for (int f = 0; f < 4; f++)
                if (_batchCount[f] > 0) Graphics.RenderMeshInstanced(rp, _frames[f], 0, _batches[f], _batchCount[f]);
        }
    }

    static class ArrayExt
    {
        public static T[] Populate<T>(this T[] a, T v) { for (int i = 0; i < a.Length; i++) a[i] = v; return a; }
    }
}

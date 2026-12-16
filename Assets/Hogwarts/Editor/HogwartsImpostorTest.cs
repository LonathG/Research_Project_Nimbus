using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Hogwarts.EditorTools
{
    /// <summary>Checks the tree impostors against the mesh LODs they replace. Never changes the open scene.</summary>
    public static class HogwartsImpostorTest
    {
        static readonly string[] Trees = { "Tree_Pine", "Tree_Oak", "Tree_Fir", "Tree_Bush" };
        static string Out { get { var d = Path.GetFullPath("HogwartsTools/Screens/Impostors"); Directory.CreateDirectory(d); return d; } }

        static Camera NewCamera(float fov, bool post)
        {
            var go = new GameObject("__ImpostorTestCam") { hideFlags = HideFlags.HideAndDontSave };
            var cam = go.AddComponent<Camera>();
            cam.fieldOfView = fov; cam.nearClipPlane = 0.1f; cam.farClipPlane = 6000; cam.allowHDR = true; cam.allowMSAA = true;
            var cd = cam.GetUniversalAdditionalCameraData();
            cd.renderPostProcessing = post;
            return cam;
        }

        static Texture2D Grab(Camera cam, int w, int h, int passes)
        {
            var rt = RenderTexture.GetTemporary(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB, 4);
            cam.targetTexture = rt;
            for (int i = 0; i < passes; i++) cam.Render();
            var prev = RenderTexture.active; RenderTexture.active = rt;
            var t = new Texture2D(w, h, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, w, h), 0, 0); t.Apply();
            RenderTexture.active = prev; cam.targetTexture = null; RenderTexture.ReleaseTemporary(rt);
            return t;
        }

        /// <summary>Each tree, every LOD, from five heights: big pictures plus coverage and colour at the real switch size.</summary>
        public static string Compare() => HogwartsLook.WithScenePipeline(() =>
        {
            var sb = new StringBuilder();
            float[] pitch = { 0, 20, 45, 70, 90 };
            foreach (var n in Trees)
            {
                var root = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/Hogwarts/HD/Prefabs/Trees/{n}.prefab"));
                root.hideFlags = HideFlags.HideAndDontSave;
                var cam = NewCamera(20, false);
                try
                {
                    root.transform.position = new Vector3(0, 900, 0);
                    root.transform.rotation = Quaternion.Euler(0, 33, 0);
                    foreach (var t in root.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = 31;
                    var g = root.GetComponent<LODGroup>();
                    var lods = g.GetLODs();
                    cam.cullingMask = 1 << 31; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(1, 0, 1);
                    cam.GetUniversalAdditionalCameraData().SetRenderer(0);
                    const int S = 320;
                    var sheet = new Texture2D(S * pitch.Length, S * lods.Length, TextureFormat.RGB24, false);
                    float swH = lods[lods.Length - 2].screenRelativeTransitionHeight;
                    var c = root.transform.TransformPoint(g.localReferencePoint);
                    for (int p = 0; p < pitch.Length; p++)
                    {
                        var dir = Quaternion.Euler(0, 57, 0) * Quaternion.Euler(-pitch[p], 0, 0) * Vector3.forward;
                        float dist = g.size * 0.6f / Mathf.Tan(10 * Mathf.Deg2Rad);
                        cam.transform.position = c + dir * dist;
                        cam.transform.rotation = Quaternion.LookRotation(-dir, pitch[p] > 89 ? Vector3.forward : Vector3.up);
                        sb.Append($"{n} pitch {pitch[p],2}: ");
                        for (int l = 0; l < lods.Length; l++)
                        {
                            for (int k = 0; k < lods.Length; k++) foreach (var r in lods[k].renderers) r.forceRenderingOff = k != l;
                            g.ForceLOD(l);
                            cam.fieldOfView = 20;
                            var big = Grab(cam, S, S, 1);
                            sheet.SetPixels(p * S, (lods.Length - 1 - l) * S, S, S, big.GetPixels()); Object.DestroyImmediate(big);
                            int px = Mathf.Max(8, Mathf.RoundToInt(1200 * swH * 1.2f));
                            var small = Grab(cam, px, px, 1);
                            double cov = 0, R = 0, G = 0, B = 0;
                            foreach (var q in small.GetPixels())
                            {   // background is pure magenta: use the green-free amount as coverage
                                float bg = Mathf.Clamp01(Mathf.Min(q.r, q.b) - q.g); float a = 1 - bg; a = a < 0.05f ? 0 : a;
                                cov += a; if (a > 0.95f) { R += q.r; G += q.g; B += q.b; }
                            }
                            int solid = small.GetPixels().Count(q => 1 - Mathf.Clamp01(Mathf.Min(q.r, q.b) - q.g) > 0.95f);
                            Object.DestroyImmediate(small);
                            solid = Mathf.Max(solid, 1);
                            sb.Append($"L{l} cov {cov / (px * px) * 100:0.0}% rgb {R / solid:0.000},{G / solid:0.000},{B / solid:0.000} | ");
                        }
                        sb.AppendLine();
                    }
                    File.WriteAllBytes($"{Out}/compare_{n}.png", sheet.EncodeToPNG()); Object.DestroyImmediate(sheet);
                }
                finally { Object.DestroyImmediate(cam.gameObject); Object.DestroyImmediate(root); }
            }
            return sb.ToString();
        });

        static float Diff(Color[] a, Color[] b, out float covered)
        {
            double d = 0; int n = 0;
            for (int i = 0; i < a.Length; i++)
            {
                bool tree = Mathf.Min(a[i].r, a[i].b) - a[i].g < 0.5f || Mathf.Min(b[i].r, b[i].b) - b[i].g < 0.5f;
                if (!tree) continue;
                n++;
                // put both on the same grass-green ground so the number is what the eye would see in the scene
                d += Vector3.Distance(Over(a[i]), Over(b[i])) / 1.732f;
            }
            covered = (float)n / a.Length;
            return n == 0 ? 0 : (float)(d / n);
        }
        static Vector3 Over(Color c)
        {
            float bg = Mathf.Clamp01(Mathf.Min(c.r, c.b) - c.g);
            return new Vector3(c.r - bg, c.g, c.b - bg) + new Vector3(0.33f, 0.38f, 0.24f) * bg;
        }

        /// <summary>How visible each LOD swap is: mean pixel change over the tree at the size where the swap happens.</summary>
        public static string Pops() => HogwartsLook.WithScenePipeline(() =>
        {
            var sb = new StringBuilder();
            foreach (var n in Trees)
            {
                var root = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/Hogwarts/HD/Prefabs/Trees/{n}.prefab"));
                root.hideFlags = HideFlags.HideAndDontSave;
                var cam = NewCamera(20, false);
                try
                {
                    root.transform.position = new Vector3(0, 900, 0);
                    foreach (var t in root.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = 31;
                    var g = root.GetComponent<LODGroup>(); var lods = g.GetLODs(); g.enabled = false;
                    cam.cullingMask = 1 << 31; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(1, 0, 1);
                    var c = root.transform.TransformPoint(g.localReferencePoint);
                    for (int l = 0; l + 1 < lods.Length; l++)
                    {
                        int px = Mathf.RoundToInt(1200 * lods[l].screenRelativeTransitionHeight * 1.2f);
                        sb.Append($"{n} LOD{l}->{(l + 2 == lods.Length ? "impostor" : "LOD" + (l + 1))} at {px / 1.2f:0} px: ");
                        foreach (float pitch in new[] { 5f, 30f, 60f, 85f })
                        {
                            double sum = 0; int views = 0;
                            for (int yaw = 0; yaw < 360; yaw += 40)
                            {
                                var dir = Quaternion.Euler(0, yaw, 0) * Quaternion.Euler(-pitch, 0, 0) * Vector3.forward;
                                cam.transform.position = c + dir * (g.size * 0.6f / Mathf.Tan(10 * Mathf.Deg2Rad));
                                cam.transform.rotation = Quaternion.LookRotation(-dir, Vector3.up);
                                var shots = new Color[2][];
                                for (int k = 0; k < 2; k++)
                                {
                                    for (int q = 0; q < lods.Length; q++) foreach (var r in lods[q].renderers) r.forceRenderingOff = q != l + k;
                                    var t = Grab(cam, px, px, 1); shots[k] = t.GetPixels(); Object.DestroyImmediate(t);
                                }
                                sum += Diff(shots[0], shots[1], out _); views++;
                            }
                            sb.Append($"{pitch}deg {sum / views * 100:0.0}%  ");
                        }
                        sb.AppendLine();
                    }
                }
                finally { Object.DestroyImmediate(cam.gameObject); Object.DestroyImmediate(root); }
            }
            return sb.ToString();
        });

        /// <summary>Flies over the open scene (close to far, then climbing to look straight down) and saves every frame.
        /// Argument: output folder, inside HogwartsTools/Screens/Impostors.</summary>
        public static string Fly(string name) => HogwartsLook.WithScenePipeline(() =>
        {
            string dir = Path.Combine(Out, name); Directory.CreateDirectory(dir);
            var t = Object.FindFirstObjectByType<Terrain>();
            t.terrainData.RefreshPrototypes(); t.Flush();
            var cam = NewCamera(60, true);
            var sb = new StringBuilder();
            try
            {
                var target = new Vector3(850, 0, 300); target.y = t.SampleHeight(target) + 10;
                const int N = 150;
                for (int i = 0; i < N; i++)
                {
                    float a = i / (float)(N - 1);
                    Vector3 pos; Quaternion rot;
                    if (a < 0.6f)
                    {   // pull straight back from 40 m to 2.6 km, slowly rising
                        float k = a / 0.6f, d = 40 * Mathf.Pow(65, k);
                        pos = target + new Vector3(-0.92f, 0, -0.39f) * d + Vector3.up * (12 + d * 0.16f);
                        rot = Quaternion.LookRotation(target - pos);
                    }
                    else
                    {   // climb over the forest until the camera looks straight down from 1.5 km
                        float k = (a - 0.6f) / 0.4f, el = Mathf.Lerp(10, 89, k) * Mathf.Deg2Rad, d = Mathf.Lerp(2600, 1500, k);
                        pos = target + new Vector3(-0.92f * Mathf.Cos(el), Mathf.Sin(el), -0.39f * Mathf.Cos(el)) * d;
                        rot = Quaternion.LookRotation(target - pos);
                    }
                    cam.transform.SetPositionAndRotation(pos, rot);
                    var img = Grab(cam, 1280, 720, i == 0 ? 4 : 1);
                    File.WriteAllBytes($"{dir}/f{i:000}.png", img.EncodeToPNG()); Object.DestroyImmediate(img);
                }
                sb.Append($"frames={N} treeDistance={t.treeDistance} lodBias={QualitySettings.lodBias}");
            }
            finally { Object.DestroyImmediate(cam.gameObject); }
            return sb.ToString();
        });
    }
}

using System.Linq;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Hogwarts.EditorTools
{
    /// <summary>Renders review screenshots of the scene from fixed viewpoints (including the VR start
    /// eye position) and measures editor-side render cost.</summary>
    public static class HogwartsCapture
    {
        static string OutDir => Path.GetFullPath(HogwartsBuilder.Hd ? "HogwartsTools/Screens/HD" : "HogwartsTools/Screens");

        public static string Shot(string name, Vector3 pos, Vector3 lookAt, float fov = 70, int w = 1920, int h = 1080)
        {
            Directory.CreateDirectory(OutDir);
            var go = new GameObject("__CaptureCam");
            try
            {
                var cam = go.AddComponent<Camera>();
                cam.transform.position = pos;
                cam.transform.rotation = Quaternion.LookRotation(lookAt - pos, Vector3.up);
                cam.fieldOfView = fov;
                cam.nearClipPlane = 0.1f; cam.farClipPlane = 6000;
                cam.allowHDR = true; cam.allowMSAA = true;
                var cd = cam.GetUniversalAdditionalCameraData();
                cd.renderPostProcessing = true;
                cd.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
                var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4 };
                cam.targetTexture = rt;
                foreach (var tr in Terrain.activeTerrains) tr.Flush();
                for (int k = 0; k < 4; k++) cam.Render(); // extra passes let LODs, streaming and terrain detail patches settle
                var prev = RenderTexture.active;
                RenderTexture.active = rt;
                var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                tex.Apply();
                RenderTexture.active = prev;
                File.WriteAllBytes(Path.Combine(OutDir, name + ".png"), tex.EncodeToPNG());
                cam.targetTexture = null;
                Object.DestroyImmediate(rt);
                Object.DestroyImmediate(tex);
            }
            finally { Object.DestroyImmediate(go); }
            return name;
        }

        public static string All() => HogwartsLook.WithScenePipeline(AllInner);
        public static string Timing() => HogwartsLook.WithScenePipeline(TimingInner);

        /// <summary>Per-feature cost at the Standalone default quality level (Ultra): toggles one feature at a time.</summary>
        public static string TimingBreakdown() => HogwartsLook.WithScenePipeline(() =>
        {
            int q = QualitySettings.GetQualityLevel();
            QualitySettings.SetQualityLevel(QualitySettings.names.Length - 1, false);
            var sb = new System.Text.StringBuilder($"quality={QualitySettings.names[QualitySettings.GetQualityLevel()]} lodBias={QualitySettings.lodBias}\n");
            var asset = (UniversalRenderPipelineAsset)QualitySettings.renderPipeline;
            var rd = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(HogwartsLook.RendererPath);
            var terrain = Object.FindFirstObjectByType<Terrain>();
            var grass = Object.FindFirstObjectByType<Hogwarts.HogwartsGrass>();
            var sun = Object.FindFirstObjectByType<Light>();
            float shadowDist = asset.shadowDistance;
            void Feature(string n, bool on) { foreach (var f in rd.rendererFeatures) if (f && f.name.Contains(n)) f.SetActive(on); }
            var cases = new (string, System.Action, System.Action)[]
            {
                ("full", () => { }, () => { }),
                ("no SSAO", () => Feature("Ambient", false), () => Feature("Ambient", true)),
                ("no fog pass", () => Feature("Atmosphere", false), () => Feature("Atmosphere", true)),
                ("no sun shadows", () => sun.shadows = LightShadows.None, () => sun.shadows = LightShadows.Soft),
                ("shadow dist 120", () => asset.shadowDistance = 120, () => asset.shadowDistance = shadowDist),
                ("no trees", () => terrain.drawTreesAndFoliage = false, () => terrain.drawTreesAndFoliage = true),
                ("no grass", () => grass.enabled = false, () => grass.enabled = true),
            };
            try
            {
                foreach (var c in cases)
                {
                    c.Item2();
                    sb.Append(c.Item1 + ": " + TimingInner().Replace("\r", "").Replace(" per eye-frame (editor, 2064x2208, MSAA4)", "").Replace("\n", " | ") + "\n");
                    c.Item3();
                }
            }
            finally { QualitySettings.SetQualityLevel(q, false); }
            return sb.ToString();
        });

        public static string Debug1() => HogwartsLook.WithScenePipeline(() =>
        {
            var t = Object.FindFirstObjectByType<Terrain>();
            var ov = GameObject.Find("Site_Overlook(Clone)") ?? GameObject.Find("Site_Overlook");
            Shot("dbg_mesa", new Vector3(380, 70, 230), new Vector3(380, 110, 420), 60, 960, 540);
            Shot("dbg_peak", new Vector3(-400, 120, 300), new Vector3(-400, 250, 700), 60, 960, 540);
            Shot("dbg_wide", new Vector3(-60, 24f, -560), new Vector3(20, 58, -120), 45, 1600, 900);
            Shot("dbg_ref_far", new Vector3(-60, 24f, -520), new Vector3(-30, 62, -110), 50, 1280, 960);
            Shot("dbg_ref", new Vector3(-70, 23.5f, -330), new Vector3(-30, 62, -110), 62, 1280, 960);
            Shot("dbg_cliff_close", new Vector3(-20, 24, -185), new Vector3(-40, 40, -130), 70, 1280, 720);
            var td = t.terrainData;
            float gy = t.SampleHeight(new Vector3(430, 0, -150)) + t.transform.position.y;
            int ar = td.alphamapResolution; float sz = td.size.x;
            string Sp(float x, float z) { var am = td.GetAlphamaps(Mathf.Clamp((int)((x + sz / 2) / sz * (ar - 1)), 0, ar - 1), Mathf.Clamp((int)((z + sz / 2) / sz * (ar - 1)), 0, ar - 1), 1, 1); return $"({am[0,0,0]:0.0},{am[0,0,1]:0.0},{am[0,0,2]:0.0},{am[0,0,3]:0.0})"; }
            string layers = string.Join(",", td.terrainLayers.Select(l => l ? l.name + ":" + (l.diffuseTexture ? l.diffuseTexture.name : "null") : "null"));
            return $"layers={layers} peak={Sp(-400, 720)} mesa={Sp(470, 440)} plateau={Sp(0, 0)} alphaTex={td.alphamapTextureCount} mat={t.materialTemplate?.shader?.name} | " + $"terrainH={t.SampleHeight(new Vector3(300, 0, -432)):0.00} overlookY={(ov ? ov.transform.position.y : -1):0.00} cam={Camera.main?.transform.position}";
        });

        static string AllInner()
        {
            var vr = (System.Collections.Generic.Dictionary<string, object>)((System.Collections.Generic.Dictionary<string, object>)MiniJson.Parse(File.ReadAllText(HogwartsBuilder.Root + "/Map/HogwartsLayout.json")))["vr"];
            var st = (System.Collections.Generic.Dictionary<string, object>)vr["start"];
            float sx = st.F("x"), sz = st.F("z"), yaw = st.F("yaw");
            var terrain = Object.FindFirstObjectByType<Terrain>();
            float sy = terrain.SampleHeight(new Vector3(sx, 0, sz));
            var eye = new Vector3(sx, sy + 0.5f + 1.65f, sz);
            var fwd = new Vector3(Mathf.Sin(yaw * Mathf.Deg2Rad), 0, Mathf.Cos(yaw * Mathf.Deg2Rad));
            Shot("01_VR_Start_View", eye, eye + fwd * 100 + Vector3.down * 4, 90);
            Shot("02_Castle_Hero", new Vector3(140, 95, -330), new Vector3(-20, 70, -30), 55);
            Shot("03_Aerial_Overview", new Vector3(520, 420, -720), new Vector3(-60, 40, 40), 55);
            Shot("04_Viaduct_Courtyard", new Vector3(-40, 53.4f, 252), new Vector3(-40, 70, 120), 75);
            Shot("05_Clock_Courtyard", new Vector3(70, 53.4f, 6), new Vector3(115, 70, 40), 80);
            Shot("06_Covered_Bridge_Greenhouses", new Vector3(285, 52, 20), new Vector3(140, 62, 30), 75);
            Shot("07_Hagrids_Hut_Forest", new Vector3(405, 44, -150), new Vector3(450, 44, -90), 75);
            Shot("08_Quidditch_Pitch", new Vector3(-300, 75, 300), new Vector3(-420, 45, 390), 70);
            Shot("09_Boathouse_Lake", new Vector3(-10, 25, -255), new Vector3(-70, 35, -170), 75);
            Shot("10_Great_Hall_Terrace", new Vector3(55, 53.4f, -99), new Vector3(-20, 70, -105), 80);
            Shot("12_Wide_Lake_View", new Vector3(-60, 24f, -560), new Vector3(20, 58, -120), 45);
            Shot("11_TopDown_Ortho_Check", new Vector3(0, 1800, -1), new Vector3(0, 0, 0), 60);
            return "captured to " + OutDir;
        }

        /// <summary>Times editor renders from the VR eye (rough CPU-side indicator only).</summary>
        public static string Tall()
        {
            var sb = new System.Text.StringBuilder();
            foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                if (r.bounds.max.y > 300) sb.Append($"{r.name} [{(r.sharedMaterial ? r.sharedMaterial.shader.name : "null")}] {r.bounds.min} {r.bounds.max}; ");
            sb.Append("scene=" + UnityEngine.SceneManagement.SceneManager.GetActiveScene().path);
            sb.Append(" sky=" + (RenderSettings.skybox ? RenderSettings.skybox.shader.name : "none"));
            return sb.ToString();
        }

        static string TimingInner()
        {
            var terrain = Object.FindFirstObjectByType<Terrain>();
            var cam = new GameObject("__TimingCam").AddComponent<Camera>();
            var sb = new System.Text.StringBuilder();
            try
            {
                cam.fieldOfView = 100; cam.farClipPlane = 6000; cam.nearClipPlane = 0.05f;
                cam.GetUniversalAdditionalCameraData().renderPostProcessing = true;
                var rt = new RenderTexture(2064, 2208, 24) { antiAliasing = 4 }; // one eye of a Quest 3 class panel
                cam.targetTexture = rt;
                var views = new (string, Vector3, Vector3)[]
                {
                    ("start", new Vector3(300, 86.2f, -432), new Vector3(0, 60, 0)),
                    ("courtyard", new Vector3(-40, 53.4f, 100), new Vector3(-40, 60, 0)),
                    ("forest", new Vector3(650, terrain.SampleHeight(new Vector3(650, 0, 0)) + 1.7f, 0), new Vector3(800, 40, 100)),
                    ("pitch", new Vector3(-420, 41.7f, 390), new Vector3(0, 60, 0)),
                };
                foreach (var v in views)
                {
                    cam.transform.position = v.Item2; cam.transform.rotation = Quaternion.LookRotation(v.Item3 - v.Item2);
                    cam.Render(); cam.Render();
                    UnityEngine.Rendering.AsyncGPUReadback.Request(rt).WaitForCompletion();
                    var sw = System.Diagnostics.Stopwatch.StartNew();
                    for (int i = 0; i < 10; i++) cam.Render();
                    double submit = sw.Elapsed.TotalMilliseconds / 10;
                    UnityEngine.Rendering.AsyncGPUReadback.Request(rt).WaitForCompletion(); // wait for the GPU to finish all 10 frames
                    sw.Stop();
                    sb.AppendLine($"{v.Item1}: submit {submit:0.00} ms, incl. GPU {sw.Elapsed.TotalMilliseconds / 10:0.00} ms per eye-frame (editor, 2064x2208, MSAA4)");
                }
                cam.targetTexture = null; Object.DestroyImmediate(rt);
            }
            finally { Object.DestroyImmediate(cam.gameObject); }
            return sb.ToString();
        }
    }
}

using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace Hogwarts.EditorTools
{
    /// <summary>Review captures for the "magical" post-processing look. Files go to their own folder.</summary>
    public static class HogwartsMagicLook
    {
        static string Dir => Path.GetFullPath("HogwartsTools/Screens/MagicLook");

        public static string Info()
        {
            var s = SceneManager.GetActiveScene();
            var vols = Object.FindObjectsByType<Volume>(FindObjectsInactive.Include, FindObjectsSortMode.None);
            var cams = Object.FindObjectsByType<Camera>(FindObjectsInactive.Include, FindObjectsSortMode.None);
            return $"scene={s.path} dirty={s.isDirty} scenes={SceneManager.sceneCount} playing={EditorApplication.isPlaying} quality={QualitySettings.names[QualitySettings.GetQualityLevel()]} pipe={GraphicsSettings.currentRenderPipeline?.name}\n"
                + string.Join("\n", vols.Select(v => $"volume {v.name} active={v.isActiveAndEnabled} prio={v.priority} profile={AssetDatabase.GetAssetPath(v.sharedProfile)}"))
                + "\n" + string.Join("\n", cams.Select(c => $"camera {c.name} active={c.isActiveAndEnabled} post={c.GetUniversalAdditionalCameraData().renderPostProcessing} pos={c.transform.position}"));
        }

        public static string ProfilePath => HogwartsBuilder.OutRoot + "/Settings/Hogwarts_PostProcess_Magic.asset";
        static string MaterialPath => HogwartsBuilder.OutRoot + "/Materials/M_Atmosphere_Magic.mat";

        /// <summary>
        /// Enchanted-dusk grade. Everything except bloom is folded into URP's single grading LUT, so it costs the same as
        /// the old look; the atmosphere pass only gets different colours. VR-safe on purpose: no vignette, grain,
        /// chromatic aberration, lens distortion, motion blur, depth of field or screen-space flares.
        /// </summary>
        public static VolumeProfile EnsureProfile()
        {
            var vp = AssetDatabase.LoadAssetAtPath<VolumeProfile>(ProfilePath);
            if (vp == null) { vp = ScriptableObject.CreateInstance<VolumeProfile>(); AssetDatabase.CreateAsset(vp, ProfilePath); }
            T Get<T>() where T : VolumeComponent
            {
                if (vp.TryGet(out T c)) return c;
                c = vp.Add<T>(false); AssetDatabase.AddObjectToAsset(c, vp); return c;
            }
            Get<Tonemapping>().mode.Override(TonemappingMode.ACES);

            var bloom = Get<Bloom>();
            bloom.threshold.Override(0.8f);
            bloom.intensity.Override(1.6f);
            bloom.scatter.Override(0.7f);
            bloom.clamp.Override(12f);                          // keeps tiny sun glints from sparkling in the headset
            bloom.tint.Override(new Color(1f, 0.80f, 0.62f));
            bloom.highQualityFiltering.Override(false);
            bloom.downscale.Override(BloomDownscaleMode.Quarter);  // a quarter of the pixels of the old half-size chain
            bloom.maxIterations.Override(5);

            var ca = Get<ColorAdjustments>();
            ca.postExposure.Override(-0.2f);
            ca.contrast.Override(20f);
            ca.saturation.Override(32f);
            ca.colorFilter.Override(new Color(1f, 0.985f, 0.98f));

            var wb = Get<WhiteBalance>();
            wb.temperature.Override(1f);
            wb.tint.Override(2.5f);

            var st = Get<SplitToning>();                        // twilight-blue shadows against rose-gold light
            st.shadows.Override(new Color(0.41f, 0.47f, 0.67f));
            st.highlights.Override(new Color(0.80f, 0.56f, 0.42f));
            st.balance.Override(-10f);

            var smh = Get<ShadowsMidtonesHighlights>();
            smh.shadows.Override(new Vector4(0.94f, 0.98f, 1.08f, 0.05f));   // lifted, so dark corners stay readable
            smh.midtones.Override(new Vector4(1.0f, 1.0f, 1.01f, 0f));
            smh.highlights.Override(new Vector4(1.06f, 1.0f, 0.93f, 0f));

            foreach (var c in vp.components) EditorUtility.SetDirty(c);
            EditorUtility.SetDirty(vp);
            return vp;
        }

        static Material EnsureAtmosphere()
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(MaterialPath);
            if (m == null)
            {
                m = new Material(AssetDatabase.LoadAssetAtPath<Material>(HogwartsBuilder.OutRoot + "/Materials/M_Atmosphere.mat"));
                AssetDatabase.CreateAsset(m, MaterialPath);
            }
            m.SetColor("_FogColor", new Color(0.40f, 0.50f, 0.74f));        // periwinkle distance
            m.SetColor("_MistColor", new Color(0.76f, 0.76f, 0.88f));       // lilac mist over the Black Lake
            m.SetColor("_SunScatterColor", new Color(1.0f, 0.56f, 0.34f));  // amber-rose glow toward the sun
            m.SetFloat("_HazeDensity", 0.00024f);
            m.SetFloat("_MistDensity", 0.0022f);
            m.SetFloat("_MistFalloff", 5.5f);
            m.SetFloat("_SunScatter", 1.3f);
            m.SetFloat("_SkyFog", 0.5f);
            EditorUtility.SetDirty(m);
            return m;
        }

        /// <summary>Points the scene volume and the scene pipeline's atmosphere pass at the magical look. Originals are kept.</summary>
        [MenuItem("Tools/Hogwarts/Look/Magical")]
        public static string Apply() => Use(EnsureProfile(), EnsureAtmosphere());

        [MenuItem("Tools/Hogwarts/Look/Original")]
        public static string Revert() => Use(
            AssetDatabase.LoadAssetAtPath<VolumeProfile>(HogwartsBuilder.OutRoot + "/Settings/Hogwarts_PostProcess.asset"),
            AssetDatabase.LoadAssetAtPath<Material>(HogwartsBuilder.OutRoot + "/Materials/M_Atmosphere.mat"));

        static string Use(VolumeProfile profile, Material atmosphere)
        {
            var go = GameObject.Find("GlobalVolume_PostProcess");
            var vol = go ? go.GetComponent<Volume>() : null;
            if (vol == null) return "ERROR no GlobalVolume_PostProcess in the open scene";
            if (vol.sharedProfile != profile)
            {
                vol.sharedProfile = profile;
                EditorUtility.SetDirty(vol);
                EditorSceneManager.MarkSceneDirty(go.scene);
            }
            var rd = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(HogwartsLook.RendererPath);
            foreach (var f in rd.rendererFeatures.OfType<FullScreenPassRendererFeature>().Where(f => f.name == "HogwartsAtmosphere"))
            {
                f.passMaterial = atmosphere;
                EditorUtility.SetDirty(f);
            }
            AssetDatabase.SaveAssets();
            return "look = " + profile.name;
        }

        /// <summary>Captures the review views; tag is the file prefix. "x_editor" style tags skip the scene pipeline.</summary>
        public static string Capture(string tag)
        {
            System.Func<string> run = () =>
            {
                Directory.CreateDirectory(Dir);
                var cam0 = Camera.main ? Camera.main.transform : null;
                if (cam0) One(tag + "_start", cam0.position, cam0.position + cam0.forward * 100 + Vector3.down * 4, 80);
                One(tag + "_hero", new Vector3(140, 95, -330), new Vector3(-20, 70, -30), 55);
                One(tag + "_lake", new Vector3(-60, 24f, -560), new Vector3(20, 58, -120), 45);
                One(tag + "_court", new Vector3(70, 53.4f, 6), new Vector3(115, 70, 40), 80);
                One(tag + "_hut", new Vector3(405, 44, -150), new Vector3(450, 44, -90), 75);
                One(tag + "_sun", new Vector3(300, 95, 60), new Vector3(-40, 75, -60), 65);
                return Dir;
            };
            return tag.Contains("editor") ? run() : HogwartsLook.WithScenePipeline(run);
        }

        static void One(string name, Vector3 pos, Vector3 look, float fov)
        {
            // HogwartsCapture writes relative to its own folder
            HogwartsCapture.Shot("../MagicLook/" + name, pos, look, fov, 1600, 900);
        }
    }
}

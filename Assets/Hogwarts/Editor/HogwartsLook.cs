using System;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Hogwarts.EditorTools
{
    /// <summary>
    /// Scene-only render pipeline + atmosphere for the Hogwarts environment, tuned for PC VR on an RTX 50-series GPU.
    /// The pipeline and renderer are copies of the project's own "Quality URP Config" / "Standalone Preset";
    /// the originals and the project's Quality/Graphics settings are left untouched. The scene swaps the
    /// copy in at runtime through <see cref="Hogwarts.HogwartsPipelineOverride"/>.
    /// </summary>
    public static class HogwartsLook
    {
        const string SrcPipe = "Assets/Settings/Project Configuration/Quality URP Config.asset";
        const string SrcRenderer = "Assets/Settings/Project Configuration/Standalone Preset.asset";
        public static string PipePath => HogwartsBuilder.OutRoot + "/Settings/Hogwarts_URP.asset";
        public static string RendererPath => HogwartsBuilder.OutRoot + "/Settings/Hogwarts_URP_Renderer.asset";
        static string AtmoMatPath => HogwartsBuilder.OutRoot + "/Materials/M_Atmosphere.mat";
        static string SkyMatPath => HogwartsBuilder.OutRoot + "/Materials/M_HogwartsSky.mat";

        // golden hour: sun low in the south-west, behind-left of the castle as seen from the overlook
        public static readonly Quaternion SunRotation = Quaternion.Euler(12f, 70f, 0f);   // low sun from the west: side-lights the castle from the left seen from the lake
        public static readonly Color SunColor = new Color(1.0f, 0.80f, 0.58f);
        public const float SunIntensity = 2.1f;

        public static UniversalRenderPipelineAsset EnsurePipeline()
        {
            if (AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipePath) == null) AssetDatabase.CopyAsset(SrcPipe, PipePath);
            if (AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererPath) == null) AssetDatabase.CopyAsset(SrcRenderer, RendererPath);
            var pipe = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipePath);
            var rd = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererPath);

            var so = new SerializedObject(pipe);
            void SetI(string n, int v) { var p = so.FindProperty(n); if (p != null) p.intValue = v; else Debug.LogWarning("[Hogwarts] no " + n); }
            void SetF(string n, float v) { var p = so.FindProperty(n); if (p != null) p.floatValue = v; else Debug.LogWarning("[Hogwarts] no " + n); }
            void SetB(string n, bool v) { var p = so.FindProperty(n); if (p != null) p.boolValue = v; else Debug.LogWarning("[Hogwarts] no " + n); }
            var list = so.FindProperty("m_RendererDataList");
            list.arraySize = 1; list.GetArrayElementAtIndex(0).objectReferenceValue = rd;
            SetI("m_DefaultRendererIndex", 0);
            SetB("m_RequireDepthTexture", true);      // atmosphere + water shoreline
            SetB("m_RequireOpaqueTexture", HogwartsBuilder.Hd);   // HD lake: screen-space reflections of castle and cliffs
            SetI("m_OpaqueDownsampling", 1);            // half resolution is plenty under ripples
            SetB("m_SupportsHDR", true);
            SetI("m_HDRColorBufferPrecision", 0);      // R11G11B10: half the bandwidth of 64-bit
            SetI("m_MSAA", 4);
            SetF("m_RenderScale", 1f);
            SetI("m_MainLightRenderingMode", 1);
            SetB("m_MainLightShadowsSupported", true);
            SetI("m_MainLightShadowmapResolution", 4096);
            SetI("m_AdditionalLightsRenderingMode", 0); // lanterns are baked; no per-pixel extra lights
            SetF("m_ShadowDistance", HogwartsBuilder.Hd ? 130f : 220f);   // HD: baked shadowmask takes over beyond
            SetI("m_ShadowCascadeCount", 4);
            var c4 = so.FindProperty("m_Cascade4Split"); if (c4 != null) c4.vector3Value = new Vector3(0.05f, 0.16f, 0.42f);
            SetF("m_CascadeBorder", 0.2f);
            SetF("m_ShadowDepthBias", 1.0f);
            SetF("m_ShadowNormalBias", 0.6f);
            SetB("m_SoftShadowsSupported", true);
            SetI("m_SoftShadowQuality", 3);            // high
            SetI("m_ColorGradingMode", 1);             // HDR grading
            SetI("m_ColorGradingLutSize", 32);
            SetB("m_UseSRPBatcher", true);
            so.ApplyModifiedPropertiesWithoutUndo();

            // renderer features: SSAO + atmosphere (rebuilt each time so re-runs stay clean)
            foreach (var f in rd.rendererFeatures.ToArray())
            {
                if (f == null) continue;
                rd.rendererFeatures.Remove(f);
                AssetDatabase.RemoveObjectFromAsset(f);
                UnityEngine.Object.DestroyImmediate(f, true);
            }
            if (HogwartsBuilder.Hd)
            {
                var rs = new SerializedObject(rd);
                foreach (var kv in new[] { ("m_CopyDepthMode", 0), ("m_DepthPrimingMode", 0) }) { var p = rs.FindProperty(kv.Item1); if (p != null) p.intValue = kv.Item2; }
                rs.ApplyModifiedPropertiesWithoutUndo();
            }
            var ssao = ScriptableObject.CreateInstance<ScreenSpaceAmbientOcclusion>();
            ssao.name = "SSAO";
            AssetDatabase.AddObjectToAsset(ssao, rd);
            var sso = new SerializedObject(ssao);
            void S(string n, Action<SerializedProperty> a) { var p = sso.FindProperty("m_Settings." + n); if (p != null) a(p); else Debug.LogWarning("[Hogwarts] ssao no " + n); }
            S("Intensity", p => p.floatValue = 1.6f);
            S("DirectLightingStrength", p => p.floatValue = 0.15f);
            S("Radius", p => p.floatValue = 0.6f);
            S("Falloff", p => p.floatValue = 120f);
            S("Downsample", p => p.boolValue = true);
            S("AfterOpaque", p => p.boolValue = HogwartsBuilder.Hd);   // HD: no depth prepass, so the forest and castle are drawn once, not twice
            S("Source", p => p.enumValueIndex = 0);     // depth only: no extra normals prepass
            S("NormalSamples", p => p.enumValueIndex = 1);
            S("AOMethod", p => p.enumValueIndex = 0);   // blue noise
            S("Samples", p => p.enumValueIndex = 1);    // medium
            S("BlurQuality", p => p.enumValueIndex = 1);
            sso.ApplyModifiedPropertiesWithoutUndo();

            var atmo = ScriptableObject.CreateInstance<FullScreenPassRendererFeature>();
            atmo.name = "HogwartsAtmosphere";
            atmo.injectionPoint = FullScreenPassRendererFeature.InjectionPoint.BeforeRenderingPostProcessing;
            atmo.fetchColorBuffer = true;
            atmo.requirements = ScriptableRenderPassInput.Depth;
            atmo.passMaterial = AtmosphereMaterial();
            atmo.passIndex = 0;
            AssetDatabase.AddObjectToAsset(atmo, rd);

            rd.rendererFeatures.Add(ssao);
            rd.rendererFeatures.Add(atmo);
            var rso = new SerializedObject(rd);
            var map = rso.FindProperty("m_RendererFeatureMap");
            map.arraySize = 2;
            AssetDatabase.TryGetGUIDAndLocalFileIdentifier(ssao, out string _, out long id0);
            AssetDatabase.TryGetGUIDAndLocalFileIdentifier(atmo, out string _, out long id1);
            map.GetArrayElementAtIndex(0).longValue = id0;
            map.GetArrayElementAtIndex(1).longValue = id1;
            rso.ApplyModifiedPropertiesWithoutUndo();
            rd.SetDirty();
            EditorUtility.SetDirty(rd);
            EditorUtility.SetDirty(pipe);
            AssetDatabase.SaveAssets();
            return pipe;
        }

        public static Material AtmosphereMaterial()
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(AtmoMatPath);
            if (m == null) { m = new Material(Shader.Find("Hogwarts/Atmosphere")); AssetDatabase.CreateAsset(m, AtmoMatPath); }
            m.shader = Shader.Find("Hogwarts/Atmosphere");
            m.SetColor("_FogColor", new Color(0.60f, 0.66f, 0.74f));
            m.SetColor("_MistColor", new Color(0.86f, 0.84f, 0.80f));
            m.SetColor("_SunScatterColor", new Color(1.0f, 0.70f, 0.42f));
            m.SetFloat("_HazeDensity", 0.00017f);
            m.SetFloat("_HazeFalloff", 240f);
            m.SetFloat("_HazeBase", 20f);
            m.SetFloat("_MistDensity", HogwartsBuilder.Hd ? 0.0010f : 0.0018f);
            m.SetFloat("_MistFalloff", 4.5f);
            m.SetFloat("_MistBase", 20.5f);
            m.SetFloat("_SunScatter", 1.5f);
            m.SetFloat("_Anisotropy", 0.72f);
            m.SetFloat("_SkyDistance", 9000f);
            m.SetFloat("_SkyFog", 0.5f);
            m.SetFloat("_MaxOpacity", 0.9f);
            m.SetFloat("_WaterLevel", 20f);
            EditorUtility.SetDirty(m);
            return m;
        }

        public static Material SkyMaterial()
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(SkyMatPath);
            if (m == null) { m = new Material(Shader.Find("Hogwarts/Sky")); AssetDatabase.CreateAsset(m, SkyMatPath); }
            m.shader = Shader.Find("Hogwarts/Sky");
            var toSun = -(SunRotation * Vector3.forward);
            m.SetVector("_SunDir", new Vector4(toSun.x, toSun.y, toSun.z, 0));
            m.SetColor("_SunColor", new Color(1.0f, 0.78f, 0.52f));
            m.SetColor("_ZenithColor", new Color(0.20f, 0.36f, 0.62f));
            m.SetColor("_HorizonColor", new Color(0.66f, 0.72f, 0.78f));
            m.SetColor("_SunHorizonColor", new Color(1.0f, 0.80f, 0.52f));
            m.SetColor("_GroundColor", new Color(0.34f, 0.34f, 0.32f));
            m.SetFloat("_SunSize", 0.028f);
            m.SetFloat("_SunIntensity", 30f);
            m.SetFloat("_SunGlow", 1.6f);
            m.SetFloat("_CloudScale", 1.1f);
            m.SetFloat("_CloudCoverage", 0.5f);
            m.SetFloat("_CloudSoftness", 0.22f);
            m.SetFloat("_CloudSpeed", 0.004f);
            m.SetColor("_CloudLitColor", new Color(1.0f, 0.90f, 0.76f));
            m.SetColor("_CloudShadowColor", new Color(0.44f, 0.48f, 0.58f));
            m.SetFloat("_Exposure", 1.0f);
            EditorUtility.SetDirty(m);
            return m;
        }

        /// <summary>Runs an editor render with the Hogwarts pipeline active, then restores the project's own.</summary>
        public static T WithScenePipeline<T>(Func<T> render)
        {
            var pipe = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipePath);
            var prev = QualitySettings.renderPipeline;
            bool fog = RenderSettings.fog; float bias = QualitySettings.lodBias;
            try
            {
                if (pipe != null) { QualitySettings.renderPipeline = pipe; RenderSettings.fog = false; if (HogwartsBuilder.Hd) QualitySettings.lodBias = 2f; /* what the Standalone level (Ultra) uses */ }
                return render();
            }
            finally
            {
                QualitySettings.renderPipeline = prev;
                RenderSettings.fog = fog; QualitySettings.lodBias = bias;
            }
        }
    }
}

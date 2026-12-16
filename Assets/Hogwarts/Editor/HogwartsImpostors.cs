using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace Hogwarts.EditorTools
{
    /// <summary>Adds a camera-facing hemi-octahedral impostor as the last LOD of the HD tree prefabs, so terrain trees
    /// stay visible for kilometres. The atlases are baked by HogwartsTools/blender_impostors.py.</summary>
    public static class HogwartsImpostors
    {
        public const string Dir = "Assets/Hogwarts/HD/Impostors";
        const string PrefabFolder = "Assets/Hogwarts/HD/Prefabs/Trees";
        public const float TreeDistance = 5000f;     // the most the terrain accepts
        const float CullHeight = 0.0001f;            // 0.01 % of the screen: smaller than a pixel
        static readonly string[] Trees = { "Tree_Pine", "Tree_Oak", "Tree_Fir", "Tree_Bush" };

        [System.Serializable] class Info { public float centerX, centerY, centerZ, halfSize; public int grid, frame, atlas; }

        /// <summary>Screen height at which the last mesh LOD hands over to the impostor.</summary>
        static float SwitchHeight(string tree) => tree == "Tree_Bush" ? 0.02f : 0.04f;

        [MenuItem("Tools/Hogwarts/Add Tree Impostors to HD Prefabs")]
        public static string AddToPrefabs()
        {
            var sb = new StringBuilder();
            foreach (var n in Trees)
            {
                string path = $"{PrefabFolder}/{n}.prefab";
                var root = PrefabUtility.LoadPrefabContents(path);
                try
                {
                    bool ok = AddLod(root, n);
                    if (ok) PrefabUtility.SaveAsPrefabAsset(root, path);
                    sb.AppendLine(n + ": " + (ok ? string.Join(" / ", root.GetComponent<LODGroup>().GetLODs().Select(l => l.screenRelativeTransitionHeight.ToString("0.####"))) : "no atlas, skipped"));
                }
                finally { PrefabUtility.UnloadPrefabContents(root); }
            }
            return sb.ToString();
        }

        /// <summary>Appends (or refreshes) the impostor LOD. Returns false when the tree has no baked atlas.</summary>
        public static bool AddLod(GameObject root, string tree)
        {
            string json = $"{Dir}/{tree}_Impostor.json";
            if (!File.Exists(json)) return false;
            var info = JsonUtility.FromJson<Info>(File.ReadAllText(json));
            var mat = ImpostorMaterial(tree, info);
            var mesh = ImpostorMesh(tree, info);
            var group = root.GetComponent<LODGroup>();

            string child = tree + "_Impostor";
            var lods = group.GetLODs().Where(l => !l.renderers.Any(r => r && r.name == child)).ToList();
            var old = root.transform.Find(child);
            var go = old ? old.gameObject : new GameObject(child);
            go.transform.SetParent(root.transform, false);
            if (!go.TryGetComponent<MeshFilter>(out var mf)) mf = go.AddComponent<MeshFilter>();
            if (!go.TryGetComponent<MeshRenderer>(out var mr)) mr = go.AddComponent<MeshRenderer>();
            mf.sharedMesh = mesh;
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = ShadowCastingMode.Off;
            mr.motionVectorGenerationMode = MotionVectorGenerationMode.Camera;
            mr.receiveGI = ReceiveGI.LightProbes;

            var last = lods[lods.Count - 1];
            last.screenRelativeTransitionHeight = SwitchHeight(tree);
            lods[lods.Count - 1] = last;
            lods.Add(new LOD(CullHeight, new Renderer[] { mr }));
            group.SetLODs(lods.ToArray());   // bounds are left alone so the existing switches keep their distances
            return true;
        }

        static Texture2D Atlas(string tree, string suffix, bool albedo)
        {
            string path = $"{Dir}/{tree}_Impostor_{suffix}.png";
            var ti = (TextureImporter)AssetImporter.GetAtPath(path);
            if (ti.maxTextureSize != 2048 || ti.sRGBTexture != albedo || !ti.ignoreMipmapLimit || ti.textureCompression != TextureImporterCompression.CompressedHQ || ti.mipMapsPreserveCoverage != albedo)
            {
                ti.textureType = TextureImporterType.Default;     // the normals are tree-space, not tangent-space
                ti.sRGBTexture = albedo; ti.alphaIsTransparency = false;
                ti.maxTextureSize = 2048; ti.mipmapEnabled = true; ti.ignoreMipmapLimit = true;
                ti.mipMapsPreserveCoverage = albedo; ti.alphaTestReferenceValue = 0.45f;
                ti.wrapMode = TextureWrapMode.Clamp; ti.filterMode = FilterMode.Trilinear; ti.anisoLevel = 1;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        static Material ImpostorMaterial(string tree, Info i)
        {
            string path = $"{Dir}/M_{tree}_Impostor.mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m == null) { m = new Material(Shader.Find("Hogwarts/TreeImpostor")); AssetDatabase.CreateAsset(m, path); }
            m.SetTexture("_AlbedoAtlas", Atlas(tree, "A", true));
            m.SetTexture("_NormalAtlas", Atlas(tree, "N", false));
            m.SetVector("_Centre", new Vector4(i.centerX, i.centerY, i.centerZ, i.halfSize));
            m.SetVector("_Grid", new Vector4(i.grid, (float)i.frame / i.atlas, i.frame, 5));
            m.enableInstancing = true;
            EditorUtility.SetDirty(m);
            AssetDatabase.SaveAssetIfDirty(m);
            return m;
        }

        static Mesh ImpostorMesh(string tree, Info i)
        {
            string path = $"{Dir}/{tree}_Impostor_Quad.asset";
            var m = AssetDatabase.LoadAssetAtPath<Mesh>(path);
            bool create = m == null;
            if (create) m = new Mesh();
            var c = new Vector3(i.centerX, i.centerY, i.centerZ);
            float h = i.halfSize;
            m.Clear();
            m.vertices = new[] { c + new Vector3(h, -h, 0), c + new Vector3(-h, -h, 0), c + new Vector3(-h, h, 0), c + new Vector3(h, h, 0) };
            m.uv = new[] { new Vector2(-1, -1), new Vector2(1, -1), new Vector2(1, 1), new Vector2(-1, 1) };
            m.triangles = new[] { 0, 1, 2, 0, 2, 3 };
            m.bounds = new Bounds(c, Vector3.one * h * 2);    // the quad turns in the shader: cover every direction
            if (create) AssetDatabase.CreateAsset(m, path); else { EditorUtility.SetDirty(m); AssetDatabase.SaveAssetIfDirty(m); }
            return m;
        }

        [MenuItem("Tools/Hogwarts/Set HD Tree Distance for Impostors")]
        public static string SetTreeDistance()
        {
            var s = SceneManager.GetActiveScene();
            if (!s.path.EndsWith("Hogwarts_VR_HD.unity")) return "open Hogwarts_VR_HD first; this is " + s.path;
            var t = Object.FindFirstObjectByType<Terrain>();
            Undo.RecordObject(t, "Tree distance");
            t.treeDistance = TreeDistance;
            EditorUtility.SetDirty(t);
            EditorSceneManager.MarkSceneDirty(s);
            return "tree distance " + t.treeDistance;
        }

        public static string Probe()
        {
            var s = SceneManager.GetActiveScene();
            var t = Object.FindFirstObjectByType<Terrain>();
            return $"scene={s.path} dirty={s.isDirty} playing={EditorApplication.isPlaying} quality={QualitySettings.names[QualitySettings.GetQualityLevel()]} bias={QualitySettings.lodBias} treeDist={t.treeDistance} trees={t.terrainData.treeInstanceCount}";
        }

        /// <summary>Writes the open scene, unsaved edits included, to a file outside Assets without touching the original.</summary>
        public static string SaveCopy(string path) => EditorSceneManager.SaveScene(SceneManager.GetActiveScene(), path, true) + " " + path;
    }
}

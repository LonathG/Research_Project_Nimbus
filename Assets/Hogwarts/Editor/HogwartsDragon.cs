using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Hogwarts.EditorTools
{
    /// <summary>
    /// Puts the dragon flyover into the main scene. The model comes from HogwartsTools/blender_dragon.py and the
    /// sounds from HogwartsTools/make_dragon_sounds.py. HogwartsBuilder.BuildScene wipes the object: run Setup again.
    /// Batch: Unity -batchmode -projectPath . -executeMethod Hogwarts.EditorTools.HogwartsDragon.Batch -quit
    /// </summary>
    public static class HogwartsDragon
    {
        const string ScenePath = "Assets/Hogwarts/HD/Scenes/Hogwarts_VR_HD.unity";
        const string RootName = "Dragon Flyover";
        const string ModelPath = "Assets/Hogwarts/Models/Creatures/Dragon_Hogwarts.fbx";   // our own dragon: HogwartsTools/Blender/HogwartsDragon.blend
        const string ControllerPath = "Assets/Hogwarts/Models/Creatures/Dragon_Hogwarts.controller";
        const string AudioFolder = "Assets/Audio/Dragon/";
        const float Scale = 1f;      // modelled at full size: 35 m wingspan, 25 m nose to tail

        const string TexFolder = "Assets/Hogwarts/Models/Creatures/Textures/";
        const string MatFolder = "Assets/Hogwarts/Models/Creatures/Materials/";

        /// <summary>URP Lit materials from the PNGs blender_fire_dragon.py and dragon_orm.py write, one per material of the model.</summary>
        static System.Collections.Generic.Dictionary<string, Material> BuildMaterials()
        {
            Texture2D Tex(string file, bool linear, bool normal)
            {
                string path = TexFolder + "DragonX_" + file + ".png";
                var ti = AssetImporter.GetAtPath(path) as TextureImporter;
                if (ti == null) return null;
                var type = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
                if (ti.textureType != type || ti.sRGBTexture == linear || ti.maxTextureSize != 4096)
                {
                    ti.textureType = type; ti.sRGBTexture = !linear; ti.maxTextureSize = 4096; ti.mipmapEnabled = true;
                    ti.textureCompression = TextureImporterCompression.CompressedHQ; ti.SaveAndReimport();
                }
                return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            }
            if (!AssetDatabase.IsValidFolder(MatFolder.TrimEnd('/'))) AssetDatabase.CreateFolder("Assets/Hogwarts/Models/Creatures", "Materials");
            var lit = Shader.Find("Universal Render Pipeline/Lit");
            var mats = new System.Collections.Generic.Dictionary<string, Material>();
            // key: material name in the FBX; textures baked by HogwartsTools/Blender/HogwartsDragon.blend
            var specs = new (string mat, string col, string nrm, Color tint, float smooth, bool twoSided)[]
            {
                ("M_Dragon_Body", "Body_col", "Body_nrm", Color.white, 0.42f, false),
                ("M_Dragon_Membrane", "Wing_col", null, new Color(0.72f, 0.55f, 0.5f), 0.25f, true),   // darker: the sun shines on the thin skin    // seen from below: both sides
                ("M_Dragon_Horn", "Body_col", "Body_nrm", Color.white, 0.35f, false),   // horns, spikes and claws share the body atlas
                ("M_Dragon_Teeth", "Body_col", "Body_nrm", Color.white, 0.5f, false),
            };
            foreach (var sp in specs)
            {
                string path = MatFolder + sp.mat + ".mat";
                var m = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (m == null) { m = new Material(lit); AssetDatabase.CreateAsset(m, path); }
                m.shader = lit;
                m.SetTexture("_BaseMap", sp.col != null ? Tex(sp.col, false, false) : null); m.SetColor("_BaseColor", sp.tint);
                var nrm = sp.nrm != null ? Tex(sp.nrm, true, true) : null;
                m.SetTexture("_BumpMap", nrm); m.SetFloat("_BumpScale", 1f);
                if (nrm != null) m.EnableKeyword("_NORMALMAP"); else m.DisableKeyword("_NORMALMAP");
                m.SetTexture("_MetallicGlossMap", null); m.DisableKeyword("_METALLICSPECGLOSSMAP");
                m.SetFloat("_Smoothness", sp.smooth); m.SetFloat("_Metallic", 0f);
                m.SetFloat("_Cull", sp.twoSided ? 0f : 2f); m.doubleSidedGI = sp.twoSided;
                EditorUtility.SetDirty(m);
                mats[sp.mat] = m;
            }
            AssetDatabase.SaveAssets();
            return mats;
        }

        public static string ConfigureImport()
        {
            var mats = BuildMaterials();
            var im = (ModelImporter)AssetImporter.GetAtPath(ModelPath);
            foreach (var kv in mats) im.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), kv.Key), kv.Value);
            im.animationType = ModelImporterAnimationType.Generic;
            im.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            im.importCameras = false; im.importLights = false;
            im.meshCompression = ModelImporterMeshCompression.Off;
            im.importBlendShapes = false;
            var clips = im.defaultClipAnimations;
            foreach (var c in clips) { c.name = c.name.Substring(c.name.LastIndexOf('|') + 1); c.loopTime = true; }
            im.clipAnimations = clips;
            im.SaveAndReimport();

            foreach (var name in new[] { "Dragon_Roar", "Dragon_Flap_1", "Dragon_Flap_2", "Dragon_Flap_3", "Dragon_Whoosh" })
            {
                var ai = (AudioImporter)AssetImporter.GetAtPath(AudioFolder + name + ".wav");
                var s = ai.defaultSampleSettings;
                s.loadType = AudioClipLoadType.DecompressOnLoad; s.compressionFormat = AudioCompressionFormat.Vorbis; s.quality = 0.85f;
                ai.defaultSampleSettings = s; ai.forceToMono = true;   // positioned in 3D
                ai.SaveAndReimport();
            }

            var all = AssetDatabase.LoadAllAssetsAtPath(ModelPath).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview")).ToArray();
            var ctrl = AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath); if (ctrl == null) ctrl = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
            var sm = ctrl.layers[0].stateMachine;
            foreach (var st in sm.states.ToArray()) sm.RemoveState(st.state);
            foreach (var name in new[] { "Fly", "Glide" })
            {
                var clip = all.FirstOrDefault(c => c.name == name);
                var st = sm.AddState(name); st.motion = clip;
                st.speed = 1f;   // the clips are made at the right pace: 2.2 s wing beat, 6 s glide
                if (name == "Fly") sm.defaultState = st;
            }
            EditorUtility.SetDirty(ctrl);
            AssetDatabase.SaveAssets();
            return "clips: " + string.Join(", ", all.Select(c => $"{c.name} {c.length:0.00}s loop={c.isLooping}"));
        }

        /// <summary>Removes the flyover from the open main scene and builds it again with the current model and sounds. Saves.</summary>
        public static string Rebuild()
        {
            var scene = SceneManager.GetActiveScene();
            if (EditorApplication.isPlayingOrWillChangePlaymode || scene.path != ScenePath) return "REFUSED\n" + HogwartsPitchSwap.Status();
            var log = ConfigureImport() + "\n";
            foreach (var g in scene.GetRootGameObjects().Where(g => g.name == RootName)) Undo.DestroyObjectImmediate(g);
            log += Setup();
            EditorSceneManager.SaveScene(scene);
            return log + "\n" + HogwartsPitchSwap.Status();
        }

        /// <summary>Adds the flyover to the open main scene. Does not save.</summary>
        public static string Setup()
        {
            var scene = SceneManager.GetActiveScene();
            if (EditorApplication.isPlayingOrWillChangePlaymode || SceneManager.sceneCount != 1 || scene.path != ScenePath) return "REFUSED\n" + HogwartsPitchSwap.Status();
            if (scene.GetRootGameObjects().Any(g => g.name == RootName)) return "REFUSED: already set up";

            var root = new GameObject(RootName);
            SceneManager.MoveGameObjectToScene(root, scene);
            var fly = root.AddComponent<DragonFlyover>();

            var dragon = new GameObject("Dragon");                     // moved and turned by the script; faces +Z
            dragon.transform.SetParent(root.transform, false);
            var fbx = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath));
            fbx.transform.SetParent(dragon.transform, false);
            fbx.transform.localScale = Vector3.one * Scale;
            // turn the model so its head points along +Z of the moving object
            var head = fbx.GetComponentsInChildren<Transform>(true).First(t => t.name == "Head");
            var tail = fbx.GetComponentsInChildren<Transform>(true).First(t => t.name == "Tail4");
            var along = dragon.transform.InverseTransformPoint(head.position) - dragon.transform.InverseTransformPoint(tail.position);
            along.y = 0;
            fbx.transform.localRotation = Quaternion.FromToRotation(along.normalized, Vector3.forward) * fbx.transform.localRotation;
            var centre = fbx.GetComponentsInChildren<Renderer>().Select(r => r.bounds).Aggregate((a, b) => { a.Encapsulate(b); return a; }).center;
            fbx.transform.position -= centre - dragon.transform.position; // the moving object sits at the dragon's middle

            var anim = fbx.GetComponent<Animator>(); if (anim == null) anim = fbx.AddComponent<Animator>();
            anim.runtimeAnimatorController = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(ControllerPath);
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            foreach (var r in fbx.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                r.allowOcclusionWhenDynamic = false;               // the old occlusion bake would hide it
                r.updateWhenOffscreen = true;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
            }

            var voiceGo = new GameObject("Dragon Voice");
            voiceGo.transform.SetParent(root.transform, false);
            var voice = voiceGo.AddComponent<AudioSource>();
            voice.playOnAwake = false; voice.spatialBlend = 1f; voice.rolloffMode = AudioRolloffMode.Logarithmic;
            voice.minDistance = 30f; voice.maxDistance = 700f; voice.dopplerLevel = 0.4f; voice.priority = 32;

            fly.model = dragon.transform; fly.animator = anim; fly.voice = voice;
            fly.flapPhase = 0.17f;   // 2.2 s beat: wings top at 0, sweep down fastest at 0.28; the flap sound peaks 0.25 s in
            AssignSounds(fly);
            fly.rings = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Golden Rings")?.transform;
            fly.flightAudio = Object.FindFirstObjectByType<FlightAudio>();
            dragon.SetActive(false);
            EditorSceneManager.MarkSceneDirty(scene);
            return Check();
        }

        static void AssignSounds(DragonFlyover fly)
        {
            AudioClip C(string n) => AssetDatabase.LoadAssetAtPath<AudioClip>(AudioFolder + n + ".wav");
            fly.roar = C("Dragon_Roar"); fly.whoosh = C("Dragon_Whoosh");
            fly.flaps = new[] { C("Dragon_Flap_1"), C("Dragon_Flap_2"), C("Dragon_Flap_3") };
        }

        /// <summary>Re-imports the sounds and puts them on the flyover already in the scene. Saves the scene.</summary>
        public static string UpdateSounds()
        {
            ConfigureImport();
            var f = Object.FindFirstObjectByType<DragonFlyover>(FindObjectsInactive.Include);
            if (f == null) return "not set up";
            Undo.RecordObject(f, "Dragon sounds");
            AssignSounds(f);
            EditorUtility.SetDirty(f);
            EditorSceneManager.MarkSceneDirty(f.gameObject.scene);
            EditorSceneManager.SaveScene(f.gameObject.scene);
            return Check();
        }

        /// <summary>
        /// The 3D dragon sounds need exactly one ear, on the head camera, so they turn with the visitor's head.
        /// Switches off every other enabled AudioListener in the scene (only when the head camera has one). Does not save.
        /// </summary>
        public static string OneEar()
        {
            var listeners = Object.FindObjectsByType<AudioListener>(FindObjectsInactive.Include, FindObjectsSortMode.None);
            var head = listeners.FirstOrDefault(l => l.isActiveAndEnabled && l.GetComponent<Camera>() != null && l.CompareTag("MainCamera"));
            var sb = new System.Text.StringBuilder("listeners: " + string.Join(", ", listeners.Select(l => $"{l.name}(enabled={l.enabled} active={l.gameObject.activeInHierarchy})")));
            if (head == null) return sb.Append("\nno enabled listener on the head camera: nothing changed").ToString();
            foreach (var l in listeners)
                if (l != head && l.enabled && l.gameObject.activeInHierarchy)
                {
                    Undo.RecordObject(l, "One ear"); l.enabled = false; EditorUtility.SetDirty(l);
                    EditorSceneManager.MarkSceneDirty(l.gameObject.scene);
                    sb.Append($"\nswitched off the listener on {l.name}");
                }
            return sb.Append($"\nhead listener: {head.name}").ToString();
        }

        /// <summary>Batch mode: opens the main scene and runs UpdateSounds.</summary>
        public static void BatchSounds()
        {
            string r;
            try { EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single); r = OneEar() + "\n"; EditorSceneManager.SaveScene(SceneManager.GetActiveScene()); r += UpdateSounds(); }
            catch (System.Exception e) { r = "ERROR " + e; }
            File.WriteAllText("HogwartsTools/Screens/dragon_batch.txt", r);
        }

        public static string Check()
        {
            var f = Object.FindFirstObjectByType<DragonFlyover>(FindObjectsInactive.Include);
            if (f == null) return "not set up";
            var smr = f.model.GetComponentInChildren<SkinnedMeshRenderer>(true);
            return $"model={f.model} anim={f.animator?.runtimeAnimatorController} roar={f.roar} flaps={(f.flaps != null ? f.flaps.Length : 0)} whoosh={f.whoosh} rings={(f.rings ? f.rings.childCount : -1)} flightAudio={f.flightAudio}"
                + $" tris={(smr ? smr.sharedMesh.triangles.Length / 3 : 0)} mats={(smr ? string.Join(",", smr.sharedMaterials.Select(m => m ? m.shader.name : "null")) : "")}\n" + HogwartsPitchSwap.Status();
        }

        /// <summary>Stills of the dragon on its path, seen from the visitor's eye, with the wings at different points of the beat.</summary>
        public static string Shots() => HogwartsLook.WithScenePipeline(() =>
        {
            var f = Object.FindFirstObjectByType<DragonFlyover>(FindObjectsInactive.Include);
            var eye = Camera.main.transform;
            var clipFly = AssetDatabase.LoadAllAssetsAtPath(ModelPath).OfType<AnimationClip>().First(c => c.name == "Fly");
            var clipGlide = AssetDatabase.LoadAllAssetsAtPath(ModelPath).OfType<AnimationClip>().First(c => c.name == "Glide");
            string dir = "../Dragon/";
            var sb = new System.Text.StringBuilder($"eye={eye.position} fwd={eye.forward}\n");
            var shots = new (string, float, float, Vector3, float)[]
            {
                // name, path fraction, wing beat fraction, where the camera looks (relative to eye: dragon or ahead), fov
                ("01_approach_behind", 0.18f, 0.1f, new Vector3(0, 0, -1), 80),
                ("02_overhead", 0.38f, 0.0f, Vector3.up, 90),
                ("03_overhead_down", 0.42f, 0.5f, Vector3.up, 90),
                ("04_ahead_glide", 0.58f, 0.3f, Vector3.zero, 80),
                ("05_away", 0.82f, 0.25f, Vector3.zero, 80),
            };
            try
            {
                foreach (var (name, u, beat, look, fov) in shots)
                {
                    var p = f.Preview(eye, u);
                    var go = f.animator.gameObject;
                    (u > 0.45f && u < 0.68f ? clipGlide : clipFly).SampleAnimation(go, beat * (u > 0.45f && u < 0.68f ? clipGlide.length : clipFly.length));
                    var target = p;   // the visitor turns to look at it
                    HogwartsCapture.Shot(dir + name, eye.position, target, fov, 1600, 900);
                    sb.AppendLine($"{name}: dragon at {p} height above eye {p.y - eye.position.y:0} m, distance {(p - eye.position).magnitude:0} m");
                }
                // a third-person look at the dragon to judge the model and the rig
                var p2 = f.Preview(eye, 0.5f);
                clipFly.SampleAnimation(f.animator.gameObject, 0.15f);
                HogwartsCapture.Shot(dir + "06_closeup", p2 + f.model.right * 30 + Vector3.up * 8 - f.model.forward * 25, p2, 50, 1600, 900);
            }
            finally
            {
                f.model.gameObject.SetActive(false);
                f.model.localPosition = Vector3.zero; f.model.localRotation = Quaternion.identity;
            }
            return sb.ToString();
        });

        /// <summary>Batch mode: opens the main scene, sets everything up, saves, takes the stills.</summary>
        public static void Batch()
        {
            var log = new System.Text.StringBuilder();
            try
            {
                EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
                log.AppendLine(ConfigureImport());
                var r = Setup();
                log.AppendLine(r);
                if (!r.StartsWith("REFUSED")) EditorSceneManager.SaveScene(SceneManager.GetActiveScene());
                log.AppendLine(Shots());
            }
            catch (System.Exception e) { log.AppendLine("ERROR " + e); }
            File.WriteAllText("HogwartsTools/Screens/dragon_batch.txt", log.ToString());
        }
    }
}

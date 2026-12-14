using UnityEngine;
using UnityEngine.Rendering;

namespace Hogwarts
{
    /// <summary>
    /// Uses the Hogwarts render pipeline asset (HDR, long-range soft shadows, SSAO, atmosphere pass) only while
    /// this scene is loaded, and restores whatever the project had before when it unloads. The project's own
    /// Quality / Graphics settings files are never edited. Runs in Play mode and in builds only.
    /// </summary>
    [DisallowMultipleComponent]
    public class HogwartsPipelineOverride : MonoBehaviour
    {
        public RenderPipelineAsset pipeline;
        [Tooltip("The pipeline's atmosphere pass replaces Unity's built-in distance fog.")]
        public bool disableUnityFog = true;
        RenderPipelineAsset _previous;
        bool _applied, _prevFog;

        void OnEnable()
        {
            if (!Application.isPlaying || pipeline == null) return;
            _previous = QualitySettings.renderPipeline;
            QualitySettings.renderPipeline = pipeline;
            _prevFog = RenderSettings.fog;
            if (disableUnityFog) RenderSettings.fog = false;
            _applied = true;
        }

        void OnDisable()
        {
            if (!_applied) return;
            QualitySettings.renderPipeline = _previous;
            RenderSettings.fog = _prevFog;
            _applied = false;
        }
    }
}

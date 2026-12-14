// Full-screen atmosphere for the Hogwarts scene (used by a Full Screen Pass renderer feature, before post-processing).
// Two analytic exponential-height fog layers (broad valley haze + low mist that hugs the Black Lake) with
// Henyey-Greenstein sun in-scattering, so the air glows warm toward the sun and stays cool away from it.
// One depth read, no ray-marching: cheap enough for stereo 90 Hz. Single-pass-instanced safe (Blit.hlsl / *_X macros).
Shader "Hogwarts/Atmosphere"
{
    Properties
    {
        _FogColor ("Ambient Haze Colour", Color) = (0.62, 0.68, 0.76, 1)
        _MistColor ("Mist Colour", Color) = (0.80, 0.80, 0.78, 1)
        _SunScatterColor ("Sun Scatter Colour", Color) = (1.0, 0.72, 0.45, 1)
        _HazeDensity ("Haze Density (1/m at base)", Float) = 0.00016
        _HazeFalloff ("Haze Height Falloff (m)", Float) = 260
        _HazeBase ("Haze Base Height", Float) = 20
        _MistDensity ("Mist Density (1/m at base)", Float) = 0.0035
        _MistFalloff ("Mist Height Falloff (m)", Float) = 9
        _MistBase ("Mist Base Height", Float) = 20
        _SunScatter ("Sun Scatter Strength", Float) = 1.4
        _Anisotropy ("Scatter Anisotropy", Range(0, 0.95)) = 0.72
        _SkyDistance ("Distance Used For Sky", Float) = 9000
        _SkyFog ("Fog Over Sky", Range(0, 1)) = 0.55
        _MaxOpacity ("Max Fog Opacity", Range(0, 1)) = 0.92
        _WaterLevel ("Water Level (rays stop here)", Float) = 20
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" }
        ZWrite Off ZTest Always Cull Off Blend Off
        Pass
        {
            Name "HogwartsAtmosphere"
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _FogColor, _MistColor, _SunScatterColor;
                float _HazeDensity, _HazeFalloff, _HazeBase, _MistDensity, _MistFalloff, _MistBase;
                float _SunScatter, _Anisotropy, _SkyDistance, _SkyFog, _MaxOpacity, _WaterLevel;
            CBUFFER_END

            // optical depth of rho(y) = a * exp(-(y - base) / falloff) along a ray from camera height y0
            float OpticalDepth(float a, float falloff, float base, float y0, float dirY, float len)
            {
                // written as a difference of two bounded exponentials: the old start * (1 - exp(-k)) form overflowed
                // (0 * inf = NaN, white) for a high camera looking down through a thin layer
                float b = 1.0 / falloff;
                float h0 = max(y0 - base, -falloff * 2.0);                 // clamp: no runaway density below the base
                float h1 = max(h0 + dirY * len, -falloff * 2.0);
                float k = b * (h1 - h0);
                if (abs(k) < 1e-3) return a * exp(-b * h0) * len;
                return a * (exp(-b * h0) - exp(-b * h1)) / (b * dirY);
            }

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float2 uv = input.texcoord;
                half4 scene = SAMPLE_TEXTURE2D_X_LOD(_BlitTexture, sampler_PointClamp, uv, 0);
                float depth = SampleSceneDepth(uv);
                #if UNITY_REVERSED_Z
                    bool sky = depth <= 1e-6;
                #else
                    bool sky = depth >= 1 - 1e-6;
                    depth = lerp(UNITY_NEAR_CLIP_VALUE, 1, depth);
                #endif
                float3 camPos = GetCameraPositionWS();
                float3 wpos = ComputeWorldSpacePosition(uv, depth, UNITY_MATRIX_I_VP);
                float3 ray = wpos - camPos;
                float len = length(ray);
                float3 dir = ray / max(len, 1e-4);
                if (sky) len = _SkyDistance;
                // the lake is drawn after the depth copy, so clip view rays at the water plane ourselves
                if (dir.y < -1e-4 && camPos.y > _WaterLevel) { float tw = (camPos.y - _WaterLevel) / -dir.y; if (tw < len) { len = tw; sky = false; } }

                float tauHaze = OpticalDepth(_HazeDensity, _HazeFalloff, _HazeBase, camPos.y, dir.y, len);
                float tauMist = sky ? 0 : OpticalDepth(_MistDensity, _MistFalloff, _MistBase, camPos.y, dir.y, len);
                if (sky) tauHaze *= _SkyFog;
                float tHaze = exp(-tauHaze), tMist = exp(-tauMist);

                // sun in-scattering (Henyey-Greenstein), normalised so the anti-sun side keeps the ambient colour
                float3 L = _MainLightPosition.xyz;
                float mu = dot(dir, L);
                float g = _Anisotropy;
                float hg = (1 - g * g) / pow(max(1e-4, 1 + g * g - 2 * g * mu), 1.5);
                float sunAmt = saturate(hg * 0.08) * _SunScatter * saturate(L.y * 4 + 0.2);
                float3 sunCol = _SunScatterColor.rgb * _MainLightColor.rgb / max(1e-3, max(_MainLightColor.r, max(_MainLightColor.g, _MainLightColor.b)));
                float3 hazeCol = _FogColor.rgb + sunCol * sunAmt;
                float3 mistCol = _MistColor.rgb + sunCol * sunAmt * 0.8;

                float3 c = scene.rgb;
                float hazeOpacity = min(1 - tHaze, _MaxOpacity);
                float mistOpacity = min(1 - tMist, _MaxOpacity);
                c = lerp(c, mistCol, mistOpacity);   // mist sits nearest the ground/water
                c = lerp(c, hazeCol, hazeOpacity);
                return half4(c, scene.a);
            }
            ENDHLSL
        }
    }
    FallBack Off
}

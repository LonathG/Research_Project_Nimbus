// Hemi-octahedral tree impostor for URP. One quad turns to face the camera; the three baked frames nearest to the
// view direction are projected onto it (corrected with the baked depth, so tall crowns do not lean) and blended. Atlases come from HogwartsTools/blender_impostors.py.
// The material values sit outside UnityPerMaterial on purpose: that keeps the shader off the SRP Batcher, so
// thousands of identical quads go through GPU instancing instead.
Shader "Hogwarts/TreeImpostor"
{
    Properties
    {
        [NoScaleOffset] _AlbedoAtlas ("Albedo (RGB) Coverage (A)", 2D) = "white" {}
        [NoScaleOffset] _NormalAtlas ("Tree-space Normal (RGB) Depth (A)", 2D) = "bump" {}
        _Tint ("Tint", Color) = (1,1,1,1)
        _Cutoff ("Alpha Cutoff", Range(0.05, 0.95)) = 0.45
        _Smoothness ("Smoothness", Range(0, 1)) = 0.12
        _DepthPush ("Depth Push (fraction of size)", Range(0, 1)) = 0.3
        [HideInInspector] _Centre ("Centre (xyz) Half Size (w)", Vector) = (0,0,0,1)
        [HideInInspector] _Grid ("Grid, Frame UV Size, Frame Texels, Max Mip", Vector) = (9, 0.109375, 224, 5)
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "TransparentCutout" "Queue" = "AlphaTest" "IgnoreProjector" = "True" "DisableBatching" = "True" }
        Cull Off
        ZWrite On

        HLSLINCLUDE
        #define _ALPHATEST_ON 1
        #define _SPECULARHIGHLIGHTS_OFF 1
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

        TEXTURE2D(_AlbedoAtlas); SAMPLER(sampler_AlbedoAtlas);
        TEXTURE2D(_NormalAtlas);
        half4 _Tint; half _Cutoff, _Smoothness; float _DepthPush; float4 _Centre, _Grid;

        struct Attributes
        {
            float4 positionOS : POSITION;
            float2 corner     : TEXCOORD0;   // -1..1
            UNITY_VERTEX_INPUT_INSTANCE_ID
        };

        struct Varyings
        {
            float4 positionCS : SV_POSITION;
            float4 uv01       : TEXCOORD0;   // position inside frames 0 and 1
            float3 uv2Fog     : TEXCOORD1;   // position inside frame 2, fog
            float3 positionWS : TEXCOORD2;
            nointerpolation float4 frame   : TEXCOORD3;   // first frame (xy), step to the second (zw); the third is +1,+1
            nointerpolation half3  weights : TEXCOORD4;
            nointerpolation float4 slope01 : TEXCOORD5;   // how far the lookup slides per unit of baked depth
            nointerpolation float2 slope2  : TEXCOORD6;
            UNITY_VERTEX_INPUT_INSTANCE_ID
            UNITY_VERTEX_OUTPUT_STEREO
        };

        // must match frame_dir() and basis() in blender_impostors.py
        float3 FrameDirection(float2 f)
        {
            float2 e = f * (2.0 / (_Grid.x - 1.0)) - 1.0;
            float2 p = float2(e.x + e.y, e.x - e.y) * 0.5;
            return normalize(float3(p.x, 1.0 - abs(p.x) - abs(p.y), p.y));
        }
        void Basis(float3 d, out float3 r, out float3 u)
        {
            r = cross(d, float3(0, 1, 0));
            float l = length(r);
            r = l > 1e-4 ? r / l : float3(-1, 0, 0);
            u = cross(r, d);
        }
        float2 ProjectToFrame(float2 f, float3 v, float3 d, out float2 slope)
        {
            float3 n = FrameDirection(f), r, u;
            Basis(n, r, u);
            float dn = max(dot(d, n), 0.2);
            slope = float2(dot(d, r), dot(d, u)) / dn;
            float3 p = v - d * (dot(v, n) / dn);      // slide along the view ray onto the frame's plane
            return float2(dot(p, r), dot(p, u)) / (2.0 * _Centre.w) + 0.5;
        }

        Varyings Vert(Attributes input)
        {
            Varyings o = (Varyings)0;
            UNITY_SETUP_INSTANCE_ID(input);
            UNITY_TRANSFER_INSTANCE_ID(input, o);
            UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);

            float3 d = IsPerspectiveProjection()
                ? TransformWorldToObject(GetCameraPositionWS()) - _Centre.xyz
                : TransformWorldToObjectDir(-GetViewForwardDir(), false);
            d = normalize(d);
            d.y = max(d.y, 0.0);                                       // the atlas stops at the horizon
            d = normalize(d + float3(1e-5, 0, 0));

            float3 r, u;
            Basis(d, r, u);
            float3 v = (r * input.corner.x + u * input.corner.y) * _Centre.w;

            float2 p = d.xz / (abs(d.x) + abs(d.y) + abs(d.z));
            float2 g = saturate(float2(p.x + p.y, p.x - p.y) * 0.5 + 0.5) * (_Grid.x - 1.0);
            float2 f0 = min(floor(g), _Grid.x - 2.0);
            float2 f = g - f0;
            float2 stepTo = f.x > f.y ? float2(1, 0) : float2(0, 1);
            float3 w = float3(1.0 - max(f.x, f.y), abs(f.x - f.y), min(f.x, f.y));
            w *= w;                                                    // favour the nearest frame: less ghosting
            o.weights = w / (w.x + w.y + w.z);
            o.frame = float4(f0, stepTo);
            o.uv01.xy = ProjectToFrame(f0, v, d, o.slope01.xy);
            o.uv01.zw = ProjectToFrame(f0 + stepTo, v, d, o.slope01.zw);
            o.uv2Fog.xy = ProjectToFrame(f0 + 1.0, v, d, o.slope2);

            float3 os = _Centre.xyz + v;
            o.positionWS = TransformObjectToWorld(os);
            o.positionCS = TransformWorldToHClip(o.positionWS);
            // depth only: bring the flat card forward to about where the crown's surface is, so slopes do not cut it
            float4 front = TransformObjectToHClip(os + d * _Centre.w * _DepthPush);
            if (IsPerspectiveProjection() && front.w > 0.1) o.positionCS.z = front.z / front.w * o.positionCS.w;
            o.uv2Fog.z = ComputeFogFactor(o.positionCS.z);
            return o;
        }

        float FrameMip(float2 uv)
        {
            float2 dx = ddx(uv) * _Grid.z, dy = ddy(uv) * _Grid.z;
            return clamp(0.5 * log2(max(max(dot(dx, dx), dot(dy, dy)), 1e-8)), 0.0, _Grid.w);   // past the last clean mip, frames would bleed
        }
        float2 AtlasUV(float2 f, float2 uv) { return (f + saturate(uv)) * _Grid.y; }
        half Inside(float2 uv) { return all(abs(uv - 0.5) < 0.499) ? 1.0h : 0.0h; }

        float2 Parallax(float2 f, float2 uv, float2 slope, float mip)
        {
            float2 p = uv;
            [unroll] for (int k = 0; k < 2; k++)
                p = uv + slope * (SAMPLE_TEXTURE2D_LOD(_NormalAtlas, sampler_AlbedoAtlas, AtlasUV(f, p), mip).a - 0.5);
            return p;
        }
        // Moves the three lookups to where the view ray really meets the baked surface; returns the mip to use.
        float Refine(inout Varyings i)
        {
            float mip = FrameMip(i.uv01.xy);
            i.uv01.xy = Parallax(i.frame.xy, i.uv01.xy, i.slope01.xy, mip);
            i.uv01.zw = Parallax(i.frame.xy + i.frame.zw, i.uv01.zw, i.slope01.zw, mip);
            i.uv2Fog.xy = Parallax(i.frame.xy + 1.0, i.uv2Fog.xy, i.slope2, mip);
            return mip;
        }

        half4 SampleAlbedo(Varyings i, float mip, out half3 w)
        {
            half4 a = SAMPLE_TEXTURE2D_LOD(_AlbedoAtlas, sampler_AlbedoAtlas, AtlasUV(i.frame.xy, i.uv01.xy), mip);
            half4 b = SAMPLE_TEXTURE2D_LOD(_AlbedoAtlas, sampler_AlbedoAtlas, AtlasUV(i.frame.xy + i.frame.zw, i.uv01.zw), mip);
            half4 c = SAMPLE_TEXTURE2D_LOD(_AlbedoAtlas, sampler_AlbedoAtlas, AtlasUV(i.frame.xy + 1.0, i.uv2Fog.xy), mip);
            w = i.weights * half3(a.a * Inside(i.uv01.xy), b.a * Inside(i.uv01.zw), c.a * Inside(i.uv2Fog.xy));
            half alpha = w.x + w.y + w.z;
            w /= max(alpha, 1e-3h);
            return half4(a.rgb * w.x + b.rgb * w.y + c.rgb * w.z, alpha);
        }
        half3 SampleNormalWS(Varyings i, float mip, half3 w)
        {
            half3 n = SAMPLE_TEXTURE2D_LOD(_NormalAtlas, sampler_AlbedoAtlas, AtlasUV(i.frame.xy, i.uv01.xy), mip).rgb * w.x
                    + SAMPLE_TEXTURE2D_LOD(_NormalAtlas, sampler_AlbedoAtlas, AtlasUV(i.frame.xy + i.frame.zw, i.uv01.zw), mip).rgb * w.y
                    + SAMPLE_TEXTURE2D_LOD(_NormalAtlas, sampler_AlbedoAtlas, AtlasUV(i.frame.xy + 1.0, i.uv2Fog.xy), mip).rgb * w.z;
            return TransformObjectToWorldNormal(n * 2.0 - 1.0 + float3(0, 1e-4, 0));
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            AlphaToMask On

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile_fog

            half4 Frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float mip = Refine(i);
                half3 w;
                half4 albedo = SampleAlbedo(i, mip, w);
                half alpha = AlphaDiscard(albedo.a, _Cutoff);

                InputData inputData = (InputData)0;
                inputData.positionWS = i.positionWS;
                inputData.positionCS = i.positionCS;
                inputData.normalWS = SampleNormalWS(i, mip, w);
                inputData.viewDirectionWS = GetWorldSpaceNormalizeViewDir(i.positionWS);
                inputData.shadowCoord = TransformWorldToShadowCoord(i.positionWS);
                inputData.bakedGI = SampleSH(inputData.normalWS);
                inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS);
                inputData.shadowMask = half4(1, 1, 1, 1);

                SurfaceData s = (SurfaceData)0;
                s.albedo = albedo.rgb * _Tint.rgb;
                s.smoothness = _Smoothness;
                s.occlusion = 1;
                s.normalTS = half3(0, 0, 1);
                s.alpha = alpha;

                half4 col = UniversalFragmentPBR(inputData, s);
                col.rgb = MixFog(col.rgb, i.uv2Fog.z);
                col.a = OutputAlpha(alpha, false);
                return col;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ColorMask R

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            half Frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                half3 w;
                float mip = Refine(i);
                clip(SampleAlbedo(i, mip, w).a - _Cutoff);
                return i.positionCS.z;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormals" }

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            half4 Frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float mip = Refine(i);
                half3 w;
                clip(SampleAlbedo(i, mip, w).a - _Cutoff);
                return half4(SampleNormalWS(i, mip, w), 0);
            }
            ENDHLSL
        }
    }
    FallBack Off
}

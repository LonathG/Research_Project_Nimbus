// Cheap opaque lake shader for VR (URP). No depth/opaque texture reads, no transparency:
// two scrolling normal maps, Fresnel-weighted environment reflection, sun glint, fog.
// Single-pass instanced stereo compatible.
Shader "Hogwarts/Water"
{
    Properties
    {
        _DeepColor ("Deep Color", Color) = (0.03, 0.12, 0.18, 1)
        _ShallowColor ("Grazing Color", Color) = (0.12, 0.30, 0.36, 1)
        [Normal][NoScaleOffset] _NormalMap ("Normal Map", 2D) = "bump" {}
        _NormalScale ("Normal Strength", Range(0, 1)) = 0.35
        _Tiling1 ("Tiling 1 (world m)", Float) = 18
        _Tiling2 ("Tiling 2 (world m)", Float) = 7
        _Speed ("Flow Speed", Float) = 0.6
        _ReflectionStrength ("Reflection Strength", Range(0, 1.5)) = 0.95
        _Smoothness ("Smoothness", Range(0, 1)) = 0.93
        _SunGlint ("Sun Glint", Float) = 3.5
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        LOD 200

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #pragma multi_compile_fog
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_NormalMap); SAMPLER(sampler_NormalMap);
            CBUFFER_START(UnityPerMaterial)
                half4 _DeepColor;
                half4 _ShallowColor;
                half _NormalScale;
                float _Tiling1;
                float _Tiling2;
                float _Speed;
                half _ReflectionStrength;
                half _Smoothness;
                half _SunGlint;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                half fogFactor : TEXCOORD1;
                UNITY_VERTEX_INPUT_INSTANCE_ID
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings vert(Attributes v)
            {
                Varyings o = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_TRANSFER_INSTANCE_ID(v, o);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                VertexPositionInputs p = GetVertexPositionInputs(v.positionOS.xyz);
                o.positionCS = p.positionCS;
                o.positionWS = p.positionWS;
                o.fogFactor = ComputeFogFactor(p.positionCS.z);
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float t = _Time.y * _Speed;
                float2 uv1 = i.positionWS.xz / _Tiling1 + float2(t * 0.020, t * 0.013);
                float2 uv2 = i.positionWS.xz / _Tiling2 + float2(-t * 0.017, t * 0.029);
                half3 n1 = UnpackNormalScale(SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, uv1), _NormalScale);
                half3 n2 = UnpackNormalScale(SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, uv2), _NormalScale * 0.7);
                half3 nTS = normalize(half3(n1.xy + n2.xy, n1.z * n2.z));
                half3 n = normalize(half3(nTS.x, nTS.z, nTS.y));

                float3 viewDirWS = GetWorldSpaceNormalizeViewDir(i.positionWS);
                half NdotV = saturate(dot(n, viewDirWS));
                half fresnel = 0.03 + 0.97 * pow(1.0 - NdotV, 5.0);

                half3 refl = reflect(-viewDirWS, n);
                half3 env = GlossyEnvironmentReflection(refl, PerceptualSmoothnessToPerceptualRoughness(_Smoothness), 1.0h);

                Light mainLight = GetMainLight(TransformWorldToShadowCoord(i.positionWS));
                half3 body = lerp(_DeepColor.rgb, _ShallowColor.rgb, pow(1.0 - NdotV, 2.0));
                half diffuse = saturate(dot(n, mainLight.direction)) * 0.35 + 0.65;
                half3 col = body * (mainLight.color * diffuse * 0.6 + SampleSH(n) * 0.8);
                col = lerp(col, env * _ReflectionStrength, saturate(fresnel));

                half3 h = normalize(mainLight.direction + viewDirWS);
                half spec = pow(saturate(dot(n, h)), 380.0) * _SunGlint + pow(saturate(dot(n, h)), 60.0) * 0.12;
                col += mainLight.color * spec * mainLight.shadowAttenuation;

                col = MixFog(col, i.fogFactor);
                return half4(col, 1);
            }
            ENDHLSL
        }
    }
    FallBack Off
}

// Lake shader for VR (URP). Opaque output (no blending, writes depth) but drawn just after the opaque pass so it can
// read the camera depth texture: depth-tinted shallows and animated shore foam. Two scrolling normal maps,
// Fresnel-weighted probe reflection, sun glint, fog. Without a depth texture it falls back to the deep colour.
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
        _ShoreColor ("Shallows Colour", Color) = (0.22, 0.25, 0.19, 1)
        _ShallowDepth ("Shallows Depth (m)", Float) = 5
        _FoamColor ("Foam Colour", Color) = (0.86, 0.86, 0.82, 1)
        _FoamWidth ("Foam Width (m)", Float) = 0.9
        [Toggle(_HOGWARTS_SSR)] _Ssr ("Screen-space reflections", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent-100" }
        ZWrite On Blend Off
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
            #pragma shader_feature_local_fragment _HOGWARTS_SSR
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareOpaqueTexture.hlsl"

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
                half4 _ShoreColor;
                float _ShallowDepth;
                half4 _FoamColor;
                float _FoamWidth;
                float _Ssr;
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
                float eyeDepth : TEXCOORD2;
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
                o.eyeDepth = -p.positionVS.z;
                return o;
            }

            #if _HOGWARTS_SSR
            // March the reflected ray in world space with growing steps against the depth texture, per eye. rgb + hit confidence.
            half4 TraceReflection(float3 ro, float3 rd, float dither)
            {
                float t = 1.5 + dither, prev = 0;
                [loop] for (int k = 0; k < 28; k++)
                {
                    float4 cs = TransformWorldToHClip(ro + rd * t);
                    if (cs.w <= 0) break;
                    float2 uv = cs.xy / cs.w * 0.5 + 0.5;
                    #if UNITY_UV_STARTS_AT_TOP
                        uv.y = 1 - uv.y;
                    #endif
                    if (any(uv < 0) || any(uv > 1)) break;
                    float scene = LinearEyeDepth(SampleSceneDepth(uv), _ZBufferParams);
                    if (scene < cs.w && cs.w - scene < (t - prev) * 2.5 + 4)
                    {
                        float a = prev, b = t;
                        [unroll] for (int q = 0; q < 5; q++)
                        {
                            float m = (a + b) * 0.5; cs = TransformWorldToHClip(ro + rd * m);
                            uv = cs.xy / cs.w * 0.5 + 0.5;
                            #if UNITY_UV_STARTS_AT_TOP
                                uv.y = 1 - uv.y;
                            #endif
                            if (LinearEyeDepth(SampleSceneDepth(uv), _ZBufferParams) < cs.w) b = m; else a = m;
                        }
                        float2 e = smoothstep(0, 0.07, uv) * smoothstep(0, 0.07, 1 - uv);
                        return half4(SampleSceneColor(uv), e.x * e.y);
                    }
                    prev = t; t = t * 1.22 + 1.2;
                }
                return 0;
            }
            #endif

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
                #if _HOGWARTS_SSR
                    n = normalize(lerp(n, half3(0, 1, 0), saturate(i.eyeDepth / 450.0) * 0.75));   // far ripples average out instead of sparkling
                #endif
                half NdotV = saturate(dot(n, viewDirWS));
                half fresnel = 0.03 + 0.97 * pow(1.0 - NdotV, 5.0);

                half3 refl = reflect(-viewDirWS, n);
                half3 env = GlossyEnvironmentReflection(refl, PerceptualSmoothnessToPerceptualRoughness(_Smoothness), 1.0h);

                #if _HOGWARTS_SSR
                    refl.y = max(refl.y, 0.012); refl = normalize(refl);
                    half4 ssr = TraceReflection(i.positionWS, refl, InterleavedGradientNoise(i.positionCS.xy, 0));
                    env = lerp(env, dot(env, half3(0.3, 0.59, 0.11)) * half3(1.0, 0.97, 0.90), 0.5);   // peaty Highland water mutes the sky blue
                    env = lerp(env, ssr.rgb, ssr.a);
                #endif

                Light mainLight = GetMainLight(TransformWorldToShadowCoord(i.positionWS));
                half3 body = lerp(_DeepColor.rgb, _ShallowColor.rgb, pow(1.0 - NdotV, 2.0));
                // water thickness along the view ray from the depth texture -> shallows tint + shore foam
                float2 suv = GetNormalizedScreenSpaceUV(i.positionCS);
                float rawD = SampleSceneDepth(suv);
                float sceneEye = LinearEyeDepth(rawD, _ZBufferParams);
                float thick = max(0, sceneEye - i.eyeDepth) * max(0.15, viewDirWS.y);   // ~vertical depth
                #if UNITY_REVERSED_Z
                    if (rawD <= 1e-6) thick = 1e4;
                #endif
                body = lerp(_ShoreColor.rgb, body, saturate(thick / _ShallowDepth));
                half foamNoise = SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, uv2 * 2.3).r;
                half foam = saturate(1 - thick / _FoamWidth) * smoothstep(0.35, 0.65, foamNoise + 0.25 * sin(_Time.y * 1.3 + thick * 9));
                #if _HOGWARTS_SSR
                    foam *= saturate(1.4 - i.eyeDepth / 160.0);
                #endif
                half diffuse = saturate(dot(n, mainLight.direction)) * 0.35 + 0.65;
                half3 col = body * (mainLight.color * diffuse * 0.6 + SampleSH(n) * 0.8);
                col = lerp(col, env * _ReflectionStrength, saturate(fresnel) * (1 - foam));
                col = lerp(col, _FoamColor.rgb * (mainLight.color * 0.55 + SampleSH(half3(0, 1, 0))), foam);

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

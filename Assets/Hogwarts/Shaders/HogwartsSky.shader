// Golden-hour skybox with procedural, sun-lit cumulus clouds. Single pass, no textures, VR (single-pass instanced) safe.
Shader "Hogwarts/Sky"
{
    Properties
    {
        _SunDir ("Direction To Sun", Vector) = (-0.6, 0.25, -0.75, 0)
        _SunColor ("Sun Colour", Color) = (1.0, 0.78, 0.52, 1)
        _ZenithColor ("Zenith", Color) = (0.16, 0.30, 0.58, 1)
        _HorizonColor ("Horizon (away from sun)", Color) = (0.58, 0.68, 0.80, 1)
        _SunHorizonColor ("Horizon (sun side)", Color) = (1.0, 0.74, 0.48, 1)
        _GroundColor ("Below Horizon", Color) = (0.36, 0.36, 0.34, 1)
        _SunSize ("Sun Angular Radius", Range(0.005, 0.1)) = 0.03
        _SunIntensity ("Sun Disk Intensity", Float) = 30
        _SunGlow ("Sun Glow", Float) = 1.6
        _CloudScale ("Cloud Scale", Float) = 1.1
        _CloudCoverage ("Cloud Coverage", Range(0, 1)) = 0.52
        _CloudSoftness ("Cloud Softness", Range(0.02, 1)) = 0.22
        _CloudSpeed ("Cloud Drift", Float) = 0.004
        _CloudLitColor ("Cloud Lit", Color) = (1.0, 0.90, 0.76, 1)
        _CloudShadowColor ("Cloud Shadow", Color) = (0.42, 0.46, 0.56, 1)
        _Exposure ("Exposure", Float) = 1.0
    }
    SubShader
    {
        Tags { "Queue" = "Background" "RenderType" = "Background" "PreviewType" = "Skybox" "RenderPipeline" = "UniversalPipeline" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _SunDir; half4 _SunColor, _ZenithColor, _HorizonColor, _SunHorizonColor, _GroundColor;
                float _SunSize, _SunIntensity, _SunGlow, _CloudScale, _CloudCoverage, _CloudSoftness, _CloudSpeed, _Exposure;
                half4 _CloudLitColor, _CloudShadowColor;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings { float4 positionCS : SV_POSITION; float3 dir : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };

            Varyings vert(Attributes v)
            {
                Varyings o = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.positionCS = TransformObjectToHClip(v.positionOS.xyz);
                o.dir = v.positionOS.xyz;
                return o;
            }

            float hash12(float2 p) { float3 p3 = frac(float3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return frac((p3.x + p3.y) * p3.z); }
            float vnoise(float2 p)
            {
                float2 i = floor(p), f = frac(p);
                float2 u = f * f * (3 - 2 * f);
                return lerp(lerp(hash12(i), hash12(i + float2(1, 0)), u.x), lerp(hash12(i + float2(0, 1)), hash12(i + float2(1, 1)), u.x), u.y);
            }
            float fbm(float2 p)
            {
                float s = 0, a = 0.5;
                const float2x2 rot = float2x2(0.8, -0.6, 0.6, 0.8);
                [unroll] for (int k = 0; k < 6; k++) { s += a * vnoise(p); p = mul(rot, p) * 2.03 + 17.1; a *= 0.5; }
                return s;
            }

            half4 frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float3 d = normalize(i.dir);
                float3 s = normalize(_SunDir.xyz);
                float mu = dot(d, s);
                float h = d.y;

                // sky gradient: warm horizon on the sun side, cool on the far side, deep blue zenith
                float2 dh = normalize(d.xz + 1e-5), sh = normalize(s.xz + 1e-5);
                float sunSide = pow(saturate(dot(dh, sh) * 0.5 + 0.5), 2.5);
                float3 horizon = lerp(_HorizonColor.rgb, _SunHorizonColor.rgb, sunSide);
                // go through a pale, desaturated band so warm horizon -> blue zenith never passes through purple
                float tz = pow(saturate(h), 0.42);
                float3 mid = lerp(horizon, float3(0.78, 0.82, 0.86), 0.65);
                float3 col = tz < 0.4 ? lerp(horizon, mid, tz / 0.4) : lerp(mid, _ZenithColor.rgb, smoothstep(0.4, 1.0, tz));
                if (h < 0) col = lerp(horizon, _GroundColor.rgb, saturate(-h * 5));

                // Mie forward-scattering glow around the sun + disk
                float g = 0.8;
                float hg = (1 - g * g) / pow(max(1e-4, 1 + g * g - 2 * g * mu), 1.5) * 0.08;
                col += _SunColor.rgb * hg * _SunGlow;
                float disk = smoothstep(cos(_SunSize * 1.15), cos(_SunSize), mu);
                col += _SunColor.rgb * disk * _SunIntensity * step(0, h + 0.02);

                // clouds projected on a curved layer
                if (h > -0.02)
                {
                    float hc = max(h, 0) + 0.1;
                    float2 uv = d.xz / hc * _CloudScale + _Time.y * _CloudSpeed * float2(1, 0.35);
                    float n = fbm(uv);
                    float n2 = fbm(uv + sh * 0.12); // density a little toward the sun -> self shadowing
                    float cov = saturate((n - (1 - _CloudCoverage)) / _CloudSoftness);
                    cov *= smoothstep(0.0, 0.16, h);              // thin out at the horizon
                    float shade = saturate(0.55 + (n - n2) * 5.0); // edges facing the sun are lit
                    float3 cloud = lerp(_CloudShadowColor.rgb, _CloudLitColor.rgb, shade);
                    cloud = lerp(cloud, horizon, 0.25 * (1 - saturate(h * 3)));   // aerial perspective
                    float rim = pow(saturate(mu), 6) * (1 - cov) * 2.5;            // silver lining near the sun
                    cloud += _SunColor.rgb * (rim + pow(saturate(mu), 24) * 1.5);
                    col = lerp(col, cloud, cov * 0.96);
                }
                return half4(col * _Exposure, 1);
            }
            ENDHLSL
        }
    }
    FallBack Off
}

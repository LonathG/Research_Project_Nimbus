// Distant mountain ring (URP, VR-safe, opaque). Per-pixel procedural material: layered rock strata, grassy lower
// slopes, snow on high, gentle ground; lit by the main light + SH; own aerial perspective toward a sky-matched haze.
Shader "Hogwarts/DistantMountains"
{
    Properties
    {
        _Tint ("Tint", Color) = (1, 1, 1, 1)
        _AmbientBoost ("Ambient Boost", Float) = 0.9
        _HazeColor ("Aerial Haze", Color) = (0.40, 0.50, 0.64, 1)
        _RockColor ("Rock", Color) = (0.34, 0.32, 0.30, 1)
        _GrassColor ("Grass", Color) = (0.28, 0.34, 0.18, 1)
        _SnowColor ("Snow", Color) = (0.84, 0.86, 0.90, 1)
        _SnowLine ("Snow Line (m)", Float) = 600
        _Detail ("Crag Detail (0 = plain)", Range(0, 1)) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry+10" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            CBUFFER_START(UnityPerMaterial)
                half4 _Tint;
                half _AmbientBoost;
                half4 _HazeColor, _RockColor, _GrassColor, _SnowColor;
                float _SnowLine;
                float _Detail;
            CBUFFER_END
            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; half4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings
            {
                float4 positionCS : SV_POSITION; float3 positionWS : TEXCOORD0; float3 normalWS : TEXCOORD1;
                half fog : TEXCOORD2; half haze : TEXCOORD3; UNITY_VERTEX_OUTPUT_STEREO
            };

            float hash13(float3 p) { p = frac(p * 0.1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
            float vnoise(float3 x)
            {
                float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
                return lerp(lerp(lerp(hash13(i), hash13(i + float3(1, 0, 0)), f.x), lerp(hash13(i + float3(0, 1, 0)), hash13(i + float3(1, 1, 0)), f.x), f.y),
                            lerp(lerp(hash13(i + float3(0, 0, 1)), hash13(i + float3(1, 0, 1)), f.x), lerp(hash13(i + float3(0, 1, 1)), hash13(i + float3(1, 1, 1)), f.x), f.y), f.z);
            }

            Varyings vert(Attributes v)
            {
                Varyings o = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                VertexPositionInputs p = GetVertexPositionInputs(v.positionOS.xyz);
                o.positionCS = p.positionCS;
                o.positionWS = p.positionWS;
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                float dist = distance(p.positionWS, GetCameraPositionWS());
                o.haze = saturate((dist - 800.0) / 3500.0) * 0.65;
                o.fog = ComputeFogFactor(p.positionCS.z);
                return o;
            }
            half4 frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float3 wp = i.positionWS;
                float3 n = normalize(i.normalWS);
                float big = vnoise(wp * 0.004), mid = vnoise(wp * 0.02), fine = vnoise(wp * 0.09);
                if (_Detail > 0)
                {
                    // crag relief finer than the mesh: tilt the normal by the gradient of 3D noise
                    float3 q = wp * 0.018; float3 q2 = wp * 0.055; const float e = 0.35;
                    float a0 = vnoise(q), b0 = vnoise(q2);
                    float3 g = float3(vnoise(q + float3(e, 0, 0)) - a0, vnoise(q + float3(0, e, 0)) - a0, vnoise(q + float3(0, 0, e)) - a0) * 1.5
                             + float3(vnoise(q2 + float3(e, 0, 0)) - b0, vnoise(q2 + float3(0, e, 0)) - b0, vnoise(q2 + float3(0, 0, e)) - b0);
                    n = normalize(n - (g - n * dot(g, n)) * _Detail * 1.3);
                }
                float slope = 1 - n.y;
                // rock with tilted bedding planes
                float strata = lerp(sin(wp.y * 0.11 + big * 6.0 + wp.x * 0.004) * 0.5 + 0.5, vnoise(float3(wp.x * 0.006, wp.y * 0.05, wp.z * 0.006)), _Detail);
                float3 rock = _RockColor.rgb * (0.72 + strata * 0.32 + mid * 0.22 + fine * 0.1);
                rock = lerp(rock, rock * float3(1.08, 0.98, 0.88), big);   // iron staining
                // grass and scree on gentler, lower ground
                float grassAmt = saturate((0.42 - slope) * 5 + (mid - 0.5)) * saturate((560 - wp.y) / 120 + big * 0.6);
                float3 grass = _GrassColor.rgb * (0.8 + mid * 0.35);
                float3 alb = lerp(rock, grass, grassAmt);
                // snow above the snow line on all but the steepest faces
                float snowAmt = saturate((wp.y - _SnowLine + (big - 0.5) * 140 + (fine - 0.5) * 120 * _Detail) / lerp(50, 170, _Detail)) * saturate((0.75 - slope) * 4);
                alb = lerp(alb, _SnowColor.rgb * (0.92 + fine * 0.08), snowAmt);

                Light l = GetMainLight();
                half ndl = saturate(dot(n, l.direction));
                half3 col = alb * _Tint.rgb * (l.color * ndl * 0.85 + SampleSH(n) * _AmbientBoost);
                col = lerp(col, _HazeColor.rgb, i.haze);
                return half4(MixFog(col, i.fog), 1);
            }
            ENDHLSL
        }
    }
    FallBack Off
}

// Falling water ribbon / spray (URP, VR-safe, transparent). UV.x across the fall, UV.y along it (0 at the lip).
// Scrolling layered streak noise, soft edges, brighter white foam toward the bottom. _Spray = 1 for the
// foam disc at the base (radial UVs, centre 0.5,0.5).
Shader "Hogwarts/Waterfall"
{
    Properties
    {
        _Color ("Water", Color) = (0.62, 0.70, 0.72, 1)
        _FoamColor ("Foam", Color) = (0.95, 0.96, 0.95, 1)
        _Speed ("Fall Speed", Float) = 1.4
        _Opacity ("Opacity", Range(0, 1)) = 0.85
        _Spray ("Spray Mode", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" "RenderPipeline" = "UniversalPipeline" }
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off Cull Off
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            CBUFFER_START(UnityPerMaterial)
                half4 _Color, _FoamColor;
                float _Speed, _Opacity, _Spray;
            CBUFFER_END
            struct A { float4 positionOS : POSITION; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct V { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };
            float hash(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
            float vnoise(float2 x)
            {
                float2 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
                return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + float2(1, 1)), f.x), f.y);
            }
            V vert(A v)
            {
                V o = (V)0;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                VertexPositionInputs p = GetVertexPositionInputs(v.positionOS.xyz);
                o.positionCS = p.positionCS; o.positionWS = p.positionWS; o.uv = v.uv;
                return o;
            }
            half4 frag(V i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float t = _Time.y * _Speed;
                Light l = GetMainLight();
                half3 lit = l.color * 0.55 + SampleSH(half3(0, 1, 0)) * 0.9;
                if (_Spray > 0.5)
                {
                    float2 d = i.uv - 0.5; float r = length(d) * 2;
                    float ang = atan2(d.y, d.x);
                    float n = vnoise(float2(ang * 3, r * 6 - t * 1.5)) * 0.6 + vnoise(float2(ang * 7, r * 12 - t * 2.3)) * 0.4;
                    float a = saturate(1 - r) * saturate(n * 1.6 - 0.25) * _Opacity;
                    return half4(_FoamColor.rgb * lit, a);
                }
                float x = i.uv.x, y = i.uv.y;
                float s1 = vnoise(float2(x * 14, y * 2.0 - t));
                float s2 = vnoise(float2(x * 31 + 7, y * 4.5 - t * 1.7));
                float streak = s1 * 0.6 + s2 * 0.4;
                float edge = smoothstep(0, 0.18, x) * smoothstep(1, 0.82, x);
                float foam = saturate(y * 1.3 - 0.2) * saturate(streak * 1.8 - 0.3);
                float a = edge * saturate(streak * 1.5 + 0.15 + y * 0.3) * _Opacity * smoothstep(0, 0.04, y);
                half3 col = lerp(_Color.rgb, _FoamColor.rgb, saturate(foam + streak * 0.35));
                return half4(col * lit, a);
            }
            ENDHLSL
        }
    }
}

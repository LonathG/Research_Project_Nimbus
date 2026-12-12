// Vertex-coloured, fully fogged backdrop shader for the distant mountain ring (URP, VR-safe).
Shader "Hogwarts/DistantMountains"
{
    Properties
    {
        _Tint ("Tint", Color) = (1, 1, 1, 1)
        _AmbientBoost ("Ambient Boost", Float) = 0.9
        _HazeColor ("Aerial Haze", Color) = (0.40, 0.50, 0.64, 1)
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
                half4 _HazeColor;
            CBUFFER_END
            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; half4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings { float4 positionCS : SV_POSITION; half3 col : COLOR; half fog : TEXCOORD0; half haze : TEXCOORD1; UNITY_VERTEX_OUTPUT_STEREO };
            Varyings vert(Attributes v)
            {
                Varyings o = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                VertexPositionInputs p = GetVertexPositionInputs(v.positionOS.xyz);
                half3 n = TransformObjectToWorldNormal(v.normalOS);
                Light l = GetMainLight();
                half ndl = saturate(dot(n, l.direction));
                o.col = v.color.rgb * _Tint.rgb * (l.color * ndl * 0.75 + SampleSH(n) * _AmbientBoost);
                float dist = distance(p.positionWS, GetCameraPositionWS());
                o.haze = saturate((dist - 800.0) / 3500.0) * 0.65;
                o.positionCS = p.positionCS;
                o.fog = ComputeFogFactor(p.positionCS.z);
                return o;
            }
            half4 frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                // own aerial perspective toward a sky-matched blue (scene fog is far too bright against the high sky)
                half3 c = lerp(i.col, _HazeColor.rgb, i.haze);
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
    FallBack Off
}

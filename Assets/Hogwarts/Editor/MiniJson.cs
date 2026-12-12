using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace Hogwarts.EditorTools
{
    /// <summary>Tiny JSON reader for the layout blueprint (objects, arrays, numbers, strings, bools).</summary>
    public static class MiniJson
    {
        public static object Parse(string s) { int i = 0; return Value(s, ref i); }

        static void Ws(string s, ref int i) { while (i < s.Length && char.IsWhiteSpace(s[i])) i++; }

        static object Value(string s, ref int i)
        {
            Ws(s, ref i);
            char c = s[i];
            if (c == '{') return Obj(s, ref i);
            if (c == '[') return Arr(s, ref i);
            if (c == '"') return Str(s, ref i);
            if (s.Substring(i).StartsWith("true")) { i += 4; return true; }
            if (s.Substring(i).StartsWith("false")) { i += 5; return false; }
            if (s.Substring(i).StartsWith("null")) { i += 4; return null; }
            int st = i;
            while (i < s.Length && "+-0123456789.eE".IndexOf(s[i]) >= 0) i++;
            return double.Parse(s.Substring(st, i - st), CultureInfo.InvariantCulture);
        }

        static Dictionary<string, object> Obj(string s, ref int i)
        {
            var d = new Dictionary<string, object>(); i++;
            while (true)
            {
                Ws(s, ref i);
                if (s[i] == '}') { i++; return d; }
                string k = Str(s, ref i); Ws(s, ref i); i++; // ':'
                d[k] = Value(s, ref i); Ws(s, ref i);
                if (s[i] == ',') i++;
            }
        }

        static List<object> Arr(string s, ref int i)
        {
            var l = new List<object>(); i++;
            while (true)
            {
                Ws(s, ref i);
                if (s[i] == ']') { i++; return l; }
                l.Add(Value(s, ref i)); Ws(s, ref i);
                if (s[i] == ',') i++;
            }
        }

        static string Str(string s, ref int i)
        {
            var sb = new StringBuilder(); i++;
            while (s[i] != '"')
            {
                if (s[i] == '\\') { i++; char e = s[i]; sb.Append(e == 'n' ? '\n' : e == 't' ? '\t' : e); }
                else sb.Append(s[i]);
                i++;
            }
            i++; return sb.ToString();
        }
    }

    /// <summary>Convenience accessors over parsed JSON objects.</summary>
    public static class J
    {
        public static float F(this Dictionary<string, object> d, string k, float def = 0)
            => d.TryGetValue(k, out var v) && v is double x ? (float)x : def;
        public static string S(this Dictionary<string, object> d, string k, string def = null)
            => d.TryGetValue(k, out var v) && v is string x ? x : def;
        public static bool B(this Dictionary<string, object> d, string k)
            => d.TryGetValue(k, out var v) && v is bool b && b;
        public static Dictionary<string, object> O(this Dictionary<string, object> d, string k)
            => d[k] as Dictionary<string, object>;
        public static List<object> A(this Dictionary<string, object> d, string k)
            => d.TryGetValue(k, out var v) ? v as List<object> : null;
        public static UnityEngine.Vector2 V2(object o)
        { var l = (List<object>)o; return new UnityEngine.Vector2((float)(double)l[0], (float)(double)l[1]); }
        public static UnityEngine.Vector3 V3(object o)
        { var l = (List<object>)o; return new UnityEngine.Vector3((float)(double)l[0], (float)(double)l[1], (float)(double)l[2]); }
    }
}

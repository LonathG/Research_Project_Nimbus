// Editor-only automation bridge used while generating the Hogwarts environment.
// It watches Temp/hogwarts_cmd.txt and runs the named static method, writing the
// outcome to Temp/hogwarts_result.txt. Safe to delete once the scene is built.
using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;

namespace Hogwarts.EditorTools
{
    [InitializeOnLoad]
    public static class HogwartsBridge
    {
        static readonly string CmdPath = Path.GetFullPath("Temp/hogwarts_cmd.txt");
        static readonly string ResultPath = Path.GetFullPath("Temp/hogwarts_result.txt");
        static double _next;

        static HogwartsBridge()
        {
            EditorApplication.update += Tick;
        }

        static void Tick()
        {
            if (EditorApplication.timeSinceStartup < _next) return;
            _next = EditorApplication.timeSinceStartup + 0.5;
            if (!File.Exists(CmdPath)) return;
            if (EditorApplication.isCompiling || EditorApplication.isUpdating) return;

            string cmd;
            try { cmd = File.ReadAllText(CmdPath).Trim(); File.Delete(CmdPath); }
            catch { return; }

            string result;
            try
            {
                result = Run(cmd);
            }
            catch (Exception e)
            {
                var inner = e is TargetInvocationException && e.InnerException != null ? e.InnerException : e;
                result = "ERROR " + inner;
            }
            File.WriteAllText(ResultPath, DateTime.Now.ToString("HH:mm:ss") + " " + cmd + "\n" + result);
        }

        static string Run(string cmd)
        {
            if (cmd == "refresh")
            {
                AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
                return "OK refreshed";
            }
            // "Namespace.Type.Method" optionally followed by a single string argument after a space
            string arg = null;
            int sp = cmd.IndexOf(' ');
            if (sp > 0) { arg = cmd.Substring(sp + 1); cmd = cmd.Substring(0, sp); }
            int dot = cmd.LastIndexOf('.');
            string typeName = cmd.Substring(0, dot), methodName = cmd.Substring(dot + 1);
            var type = AppDomain.CurrentDomain.GetAssemblies()
                .Select(a => a.GetType(typeName)).FirstOrDefault(t => t != null);
            if (type == null) return "ERROR type not found " + typeName;
            var m = type.GetMethod(methodName, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
            if (m == null) return "ERROR method not found " + methodName;
            object r = m.GetParameters().Length == 1 ? m.Invoke(null, new object[] { arg }) : m.Invoke(null, null);
            return "OK " + (r ?? "");
        }
    }
}

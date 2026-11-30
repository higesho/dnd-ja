// .NET アセンブリの IL を走査し、指定した名前のメンバーを呼ぶメソッドと、そのメソッドの文字列定数を表示する
//   ilscan <dll> <メンバー名の一部>...   [-s] を付けるとそのメソッドの ldstr も出す
//   ilscan <dll> -m <型名.メソッド名の一部>  そのメソッドの呼び出しと ldstr を全部出す
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Reflection.Emit;
using System.Text;

class IlScan
{
    static Dictionary<short, OpCode> ops = new Dictionary<short, OpCode>();

    static void Init()
    {
        foreach (var f in typeof(OpCodes).GetFields(BindingFlags.Public | BindingFlags.Static)) {
            var o = (OpCode)f.GetValue(null);
            ops[o.Value] = o;
        }
    }

    static IEnumerable<KeyValuePair<OpCode, int>> Walk(byte[] il)
    {
        int i = 0;
        while (i < il.Length) {
            short v = il[i];
            if (v == 0xFE && i + 1 < il.Length) { v = (short)(0xFE00 | il[i + 1]); i += 2; } else i++;
            OpCode o;
            if (!ops.TryGetValue(v, out o)) yield break;
            int tok = 0;
            switch (o.OperandType) {
                case OperandType.InlineNone: break;
                case OperandType.ShortInlineBrTarget: case OperandType.ShortInlineI: case OperandType.ShortInlineVar: i += 1; break;
                case OperandType.InlineVar: i += 2; break;
                case OperandType.InlineI8: case OperandType.InlineR: i += 8; break;
                case OperandType.InlineSwitch: { int n = BitConverter.ToInt32(il, i); i += 4 + 4 * n; break; }
                default: tok = BitConverter.ToInt32(il, i); i += 4; break;
            }
            yield return new KeyValuePair<OpCode, int>(o, tok);
        }
    }

    static int Main(string[] a)
    {
        Init();
        var dir = Path.GetDirectoryName(Path.GetFullPath(a[0]));
        AppDomain.CurrentDomain.ReflectionOnlyAssemblyResolve += (s, e) => {
            var n = new AssemblyName(e.Name).Name;
            foreach (var c in new[] { n + ".dll", n + "64.dll", n + ".exe" }) {
                var p = Path.Combine(dir, c);
                if (File.Exists(p)) return Assembly.ReflectionOnlyLoadFrom(p);
            }
            return Assembly.ReflectionOnlyLoad(e.Name);
        };
        var asm = Assembly.ReflectionOnlyLoadFrom(a[0]);
        bool methodMode = a.Length > 2 && a[1] == "-m";
        bool withStr = Array.IndexOf(a, "-s") >= 0;
        var pats = new List<string>();
        for (int k = methodMode ? 2 : 1; k < a.Length; k++) if (a[k] != "-s") pats.Add(a[k]);
        Type[] types;
        try { types = asm.GetTypes(); } catch (ReflectionTypeLoadException ex) { types = ex.Types; }
        foreach (var t in types) {
            if (t == null) continue;
            MethodBase[] ms;
            try {
                var l = new List<MethodBase>();
                l.AddRange(t.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly));
                l.AddRange(t.GetConstructors(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly));
                ms = l.ToArray();
            } catch { continue; }
            foreach (var m in ms) {
                byte[] il;
                try { var b = m.GetMethodBody(); if (b == null) continue; il = b.GetILAsByteArray(); } catch { continue; }
                string full = t.FullName + "." + m.Name;
                var hits = new List<string>();
                var strs = new List<string>();
                foreach (var op in Walk(il)) {
                    if (op.Key.OperandType == OperandType.InlineString) {
                        try { strs.Add(m.Module.ResolveString(op.Value)); } catch { }
                    } else if (op.Key.OperandType == OperandType.InlineMethod || op.Key.OperandType == OperandType.InlineField || op.Key.OperandType == OperandType.InlineTok) {
                        string nm;
                        try { var mem = m.Module.ResolveMember(op.Value); nm = (mem.DeclaringType != null ? mem.DeclaringType.Name + "::" : "") + mem.Name; } catch { continue; }
                        if (methodMode) hits.Add(op.Key.Name + " " + nm);
                        else foreach (var p in pats) if (nm.IndexOf(p, StringComparison.OrdinalIgnoreCase) >= 0) hits.Add(nm);
                    }
                }
                if (methodMode) {
                    bool match = false;
                    foreach (var p in pats) if (full.IndexOf(p, StringComparison.OrdinalIgnoreCase) >= 0) match = true;
                    if (!match) continue;
                    Console.WriteLine("== " + full);
                    foreach (var h in hits) Console.WriteLine("   " + h);
                    foreach (var s in strs) Console.WriteLine("   \"" + s.Replace("\n", "\\n") + "\"");
                } else if (hits.Count > 0) {
                    Console.WriteLine(full + " : " + string.Join(", ", hits.ToArray()));
                    if (withStr) foreach (var s in strs) Console.WriteLine("   \"" + s.Replace("\n", "\\n") + "\"");
                }
            }
        }
        return 0;
    }
}

// プロパティ欄の名前・分類・説明・列挙の値のうち、言語資源に項目がない（英語の名前がそのまま出る）ものを書き出す
//   propkeys <ゲームのフォルダ> <出力.tsv>
//   出力: アセンブリ TAB リソース名 TAB キー TAB 英語の見出し（推定）
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Resources;
using System.Text;
using System.Text.RegularExpressions;

class PropKeys
{
    static string dir;
    static Dictionary<string, HashSet<string>> keys = new Dictionary<string, HashSet<string>>(); // アセンブリ名 → キー（小文字）

    static HashSet<string> KeysOf(Assembly a)
    {
        string n = a.GetName().Name;
        HashSet<string> s;
        if (keys.TryGetValue(n, out s)) return s;
        s = new HashSet<string>();
        foreach (var r in a.GetManifestResourceNames()) {
            if (!r.EndsWith(".resources")) continue;
            using (var st = a.GetManifestResourceStream(r))
            using (var rr = new ResourceReader(st)) {
                var e = rr.GetEnumerator();
                while (e.MoveNext()) s.Add(((string)e.Key).ToLowerInvariant());
            }
        }
        keys[n] = s;
        return s;
    }

    static string ResName(Assembly a)
    {
        string n = a.GetName().Name;
        if (n.EndsWith("64")) n = n.Substring(0, n.Length - 2);
        return n + "." + n + "Resources.resources";
    }

    static string Pretty(string s)
    {
        return Regex.Replace(s, "(?<=[a-z0-9])(?=[A-Z])", " ");
    }

    static int Main(string[] args)
    {
        dir = args[0];
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) => {
            var n = new AssemblyName(e.Name).Name;
            foreach (var c in new[] { n + ".dll", n + "64.dll" }) {
                var p = Path.Combine(dir, c);
                if (File.Exists(p)) return Assembly.LoadFrom(p);
            }
            return null;
        };
        var outl = new List<string>();
        var seen = new HashSet<string>();
        foreach (var file in new[] { "NWN2Toolset64.dll", "OEIShared64.dll" }) {
            var asm = Assembly.LoadFrom(Path.Combine(dir, file));
            Type[] types;
            try { types = asm.GetTypes(); } catch (ReflectionTypeLoadException ex) { types = ex.Types; }
            foreach (var t in types) {
                if (t == null) continue;
                PropertyInfo[] props;
                try { props = t.GetProperties(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly); } catch { continue; }
                foreach (var p in props) {
                    IList<CustomAttributeData> cad;
                    try { cad = p.GetCustomAttributesData(); } catch { continue; }
                    bool oei = false, hidden = false;
                    string cat = null, descType = null, descName = null;
                    foreach (var c in cad) {
                        string an = c.AttributeType.Name;
                        if (an == "BrowsableAttribute" && c.ConstructorArguments.Count == 1 && (bool)c.ConstructorArguments[0].Value == false) hidden = true;
                        if (an == "OEICategoryAttribute") { oei = true; cat = (string)c.ConstructorArguments[c.ConstructorArguments.Count - 1].Value; }
                        if (an == "OEIDescriptionAttribute") {
                            oei = true;
                            if (c.ConstructorArguments.Count == 2) { descType = ((Type)c.ConstructorArguments[0].Value).FullName; descName = (string)c.ConstructorArguments[1].Value; }
                        }
                    }
                    if (!oei || hidden) continue;
                    // 名前: 型とその基底・インターフェースのどれかに項目があればよい
                    var ks = KeysOf(asm);
                    bool found = false;
                    for (Type b = t; b != null && b != typeof(object); b = b.BaseType) {
                        if (ks.Contains((b.FullName + "." + p.Name).Replace('.', '_').ToLowerInvariant())) { found = true; break; }
                    }
                    if (!found) foreach (var i in t.GetInterfaces()) {
                        if (ks.Contains((i.FullName + "." + p.Name).Replace('.', '_').ToLowerInvariant())) { found = true; break; }
                    }
                    string k = (t.FullName + "." + p.Name).Replace('.', '_');
                    if (!found && seen.Add(k)) outl.Add(asm.GetName().Name + "\t" + ResName(asm) + "\t" + k + "\t" + Pretty(p.Name));
                    if (cat != null) {
                        string ck = "Category_" + cat;
                        // 分類はどのアセンブリの資源でもよいので両方を見る
                        if (!ks.Contains(ck.ToLowerInvariant()) && seen.Add(ck)) outl.Add(asm.GetName().Name + "\t" + ResName(asm) + "\t" + ck + "\t" + Pretty(cat));
                    }
                    if (descType != null) {
                        string dk;
                        if (descName.StartsWith("Description_")) dk = descName;
                        else if (descType.EndsWith("ResourceDummy")) dk = "Description_" + descName;
                        else dk = ("Description_" + descType + "." + descName).Replace('.', '_');
                        if (!ks.Contains(dk.ToLowerInvariant()) && seen.Add(dk)) outl.Add(asm.GetName().Name + "\t" + ResName(asm) + "\t" + dk + "\t(description of " + Pretty(descName) + ")");
                    }
                    // 列挙の値
                    Type pt = p.PropertyType;
                    if (pt.IsEnum && pt.Assembly == asm) {
                        foreach (var en in Enum.GetNames(pt)) {
                            string ek = (pt.FullName + "." + en).Replace('.', '_').Replace('+', '_');
                            if (!ks.Contains(ek.ToLowerInvariant()) && seen.Add(ek)) outl.Add(asm.GetName().Name + "\t" + ResName(asm) + "\t" + ek + "\t" + Pretty(en));
                        }
                    }
                }
            }
        }
        File.WriteAllLines(args[1], outl.ToArray(), new UTF8Encoding(false));
        Console.WriteLine(outl.Count);
        return 0;
    }
}

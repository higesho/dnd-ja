// NWN2 ツールセットの .NET リソース（.resources）の文字列を読み書きする
//   restool dump <dll> <out.tsv>             埋め込みの .resources の文字列を書き出す（名前 TAB キー TAB 値）
//   restool build <in.tsv> <outdir> <culture> 名前ごとに <名前の .resources を除いた部分>.<culture>.resources を作る
//   restool names <dll>                       埋め込みリソースの名前の一覧
// 値の \ \r \n \t は逃がし文字で書く
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Resources;
using System.Text;

class ResTool
{
    static string Esc(string s)
    {
        return s.Replace("\\", "\\\\").Replace("\r", "\\r").Replace("\n", "\\n").Replace("\t", "\\t");
    }

    static string Unesc(string s)
    {
        var b = new StringBuilder();
        for (int i = 0; i < s.Length; i++) {
            char c = s[i];
            if (c == '\\' && i + 1 < s.Length) {
                char n = s[++i];
                if (n == 'n') b.Append('\n');
                else if (n == 'r') b.Append('\r');
                else if (n == 't') b.Append('\t');
                else if (n == '\\') b.Append('\\');
                else { b.Append('\\'); b.Append(n); }
            } else b.Append(c);
        }
        return b.ToString();
    }

    static int Main(string[] a)
    {
        if (a.Length >= 2 && a[0] == "names") {
            var asm = Assembly.ReflectionOnlyLoadFrom(a[1]);
            foreach (var n in asm.GetManifestResourceNames()) Console.WriteLine(n);
            return 0;
        }
        if (a.Length >= 3 && a[0] == "dump") {
            var asm = Assembly.ReflectionOnlyLoadFrom(a[1]);
            int total = 0;
            using (var w = new StreamWriter(a[2], false, new UTF8Encoding(false))) {
                foreach (var n in asm.GetManifestResourceNames()) {
                    if (!n.EndsWith(".resources")) continue;
                    using (var s = asm.GetManifestResourceStream(n))
                    using (var r = new ResourceReader(s)) {
                        var e = r.GetEnumerator();
                        while (true) {
                            bool ok;
                            try { ok = e.MoveNext(); } catch (Exception ex) { Console.Error.WriteLine(n + ": " + ex.Message); break; }
                            if (!ok) break;
                            object v;
                            try { v = e.Value; } catch { continue; }
                            var str = v as string;
                            if (str == null) continue;
                            w.WriteLine(n + "\t" + e.Key + "\t" + Esc(str));
                            total++;
                        }
                    }
                }
            }
            Console.WriteLine(a[1] + " -> " + total);
            return 0;
        }
        if (a.Length >= 4 && a[0] == "build") {
            var groups = new Dictionary<string, List<KeyValuePair<string, string>>>();
            foreach (var line in File.ReadAllLines(a[1], Encoding.UTF8)) {
                if (line.Length == 0 || line[0] == '#') continue;
                var p = line.Split(new[] { '\t' }, 3);
                if (p.Length < 3) continue;
                List<KeyValuePair<string, string>> l;
                if (!groups.TryGetValue(p[0], out l)) groups[p[0]] = l = new List<KeyValuePair<string, string>>();
                l.Add(new KeyValuePair<string, string>(p[1], Unesc(p[2])));
            }
            Directory.CreateDirectory(a[2]);
            foreach (var g in groups) {
                var baseName = g.Key.Substring(0, g.Key.Length - ".resources".Length);
                var path = Path.Combine(a[2], baseName + "." + a[3] + ".resources");
                using (var rw = new ResourceWriter(path)) {
                    foreach (var kv in g.Value) rw.AddResource(kv.Key, kv.Value);
                }
                Console.WriteLine(path);
            }
            return 0;
        }
        Console.Error.WriteLine("usage: restool dump <dll> <out.tsv> | build <in.tsv> <outdir> <culture> | names <dll>");
        return 1;
    }
}

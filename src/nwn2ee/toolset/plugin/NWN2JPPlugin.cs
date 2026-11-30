// NWN2 ツールセット 日本語化プラグイン
// 拡張パックの設計図のうち、パレットの分類（Classification）が英語で直書きされているものを、
// 日本語の分類にそろえる（ゲームのフォルダの nwn2jp\ts_classif.tsv の表を使う）。
// 置き換えるのはツールセットの中の表示用の値だけで、ゲームのデータは書き換えない。
// また、.mod に書くモジュールの説明が日本語で化けないようにする（下の ErfDesc）。
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using NWN2Toolset;
using NWN2Toolset.NWN2.Data.Blueprints;
using NWN2Toolset.NWN2.Data.Templates;
using NWN2Toolset.Plugins;
using OEIShared.Utils;
using TD.SandBar;

namespace NWN2JP
{
    public class NWN2JPPlugin : INWN2Plugin
    {
        private MenuButtonItem m_cMenuItem;
        private object m_cPreferences;

        public string Name { get { return "NWN2JP"; } }
        public string DisplayName { get { return "日本語化"; } }
        public string MenuName { get { return "日本語の分類にそろえる"; } }
        public MenuButtonItem PluginMenuItem { get { return m_cMenuItem; } }
        public object Preferences { get { return m_cPreferences; } set { m_cPreferences = value; } }

        public void Load(INWN2PluginHost cHost) { }
        public void Unload(INWN2PluginHost cHost) { }
        public void Shutdown(INWN2PluginHost cHost) { }

        public void Startup(INWN2PluginHost cHost)
        {
            m_cMenuItem = cHost.GetMenuForPlugin(this);
            m_cMenuItem.Activate += delegate { Apply(); };
            Log("startup");
            try { ErfDesc.Install(); } catch (Exception ex) { Log("erfdesc " + ex); }
            // 設計図は起動の途中で読まれるので、読み終わるのを待ってから当てる
            m_iLast = -1;
            m_cTimer = new System.Windows.Forms.Timer();
            m_cTimer.Interval = 1000;
            m_cTimer.Tick += delegate {
                int c = CountBlueprints();
                if (c > 0 && c == m_iLast) {
                    m_cTimer.Stop();
                    try { Apply(); } catch (Exception ex) { Log(ex.ToString()); }
                }
                m_iLast = c;
            };
            m_cTimer.Start();
            // プロパティの窓の題（「jp_area Properties」など、英語で直書き）を日本語にする
            m_cTitleTimer = new System.Windows.Forms.Timer();
            m_cTitleTimer.Interval = 300;
            m_cTitleTimer.Tick += delegate {
                try { FixTitles(); } catch (Exception ex) { m_cTitleTimer.Stop(); Log("titles " + ex); }
            };
            m_cTitleTimer.Start();
        }

        private System.Windows.Forms.Timer m_cTitleTimer;
        private static FieldInfo s_dock;

        private static string JaTitle(string t)
        {
            if (t == null) return null;
            string head;
            if (t.EndsWith(" Properties")) head = t.Substring(0, t.Length - 11);
            else if (t.EndsWith(" プロパティ") && t.Length > 6) head = t.Substring(0, t.Length - 6);  // 訳の表から作られた題
            else return null;
            if (head.Trim().Length == 0) return null;
            if (head == "Module") return "モジュールのプロパティ";
            if (head == "Journal") return "日誌のプロパティ";
            if (head == "Faction") return "陣営のプロパティ";
            return head + " のプロパティ";
        }

        private static void FixTitles()
        {
            var app = NWN2ToolsetMainForm.App;
            if (app == null) return;
            if (s_dock == null) s_dock = typeof(NWN2ToolsetMainForm).GetField("m_cDockingManager", BindingFlags.NonPublic | BindingFlags.Instance);
            if (s_dock == null) return;
            object dm = s_dock.GetValue(app);
            if (dm == null) return;
            var contents = dm.GetType().GetProperty("Contents").GetValue(dm, null) as IEnumerable;
            if (contents == null) return;
            foreach (object c in contents) {
                foreach (string pn in new[] { "FullTitle", "Title" }) {
                    PropertyInfo p = c.GetType().GetProperty(pn);
                    if (p == null || !p.CanWrite) continue;
                    string ja = JaTitle(p.GetValue(c, null) as string);
                    if (ja != null) p.SetValue(c, ja, null);
                }
            }
        }

        private System.Windows.Forms.Timer m_cTimer;
        private int m_iLast;

        // プラグインは <ゲーム>\nwn2toolset\Plugins64 にあり、表は <ゲーム>\nwn2jp にある
        private static string JpDir()
        {
            string dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            return Path.GetFullPath(Path.Combine(dir, @"..\..\nwn2jp"));
        }

        private static void Log(string s)
        {
            try {
                string d = JpDir();
                if (File.Exists(Path.Combine(d, "debug.txt")))
                    File.AppendAllText(Path.Combine(d, "tsplugin.log"), DateTime.Now.ToString("HH:mm:ss ") + s + "\r\n", Encoding.UTF8);
            } catch (Exception) { }
        }

        private static int CountBlueprints()
        {
            NWN2GlobalBlueprintManager m = NWN2GlobalBlueprintManager.Instance;
            if (m == null || m.BlueprintCollections == null) return 0;
            int n = 0;
            foreach (object coll in m.BlueprintCollections) {
                var c = coll as ICollection;
                if (c != null) n += c.Count;
            }
            return n;
        }

        private static Dictionary<string, string> LoadTable()
        {
            var t = new Dictionary<string, string>();
            string p = Path.Combine(JpDir(), "ts_classif.tsv");
            if (!File.Exists(p)) return t;
            foreach (string line in File.ReadAllLines(p, Encoding.UTF8)) {
                if (line.Length == 0 || line[0] == '#') continue;
                string[] a = line.Split('\t');
                if (a.Length >= 2 && a[0].Length > 0) t[a[0]] = a[1];
            }
            return t;
        }

        private static void Apply()
        {
            var t = LoadTable();
            if (t.Count == 0) return;
            NWN2GlobalBlueprintManager m = NWN2GlobalBlueprintManager.Instance;
            if (m == null || m.BlueprintCollections == null) return;
            int n = 0;
            foreach (object coll in m.BlueprintCollections) {
                var e = coll as IEnumerable;
                if (e == null) continue;
                foreach (object o in e) {
                    var obj = o as INWN2Object;
                    if (obj == null) continue;
                    string c = obj.Classification;
                    if (string.IsNullOrEmpty(c)) continue;
                    string[] s = c.Split('|');
                    bool changed = false;
                    for (int i = 0; i < s.Length; i++) {
                        string r;
                        if (t.TryGetValue(s[i], out r)) { s[i] = r; changed = true; }
                    }
                    if (changed) { obj.Classification = string.Join("|", s); n++; }
                }
            }
            Log("table " + t.Count + ", changed " + n + " of " + CountBlueprints());
            if (n > 0 && NWN2ToolsetMainForm.App != null && NWN2ToolsetMainForm.App.BlueprintView != null)
                NWN2ToolsetMainForm.App.BlueprintView.ResetContents();
        }

        internal static void LogS(string s) { Log(s); }
    }

    // .mod の頭にあるモジュールの説明（ゲームのモジュール一覧に出る）は、元のままだと 1 字を 1 バイトに
    // 切り詰めて書かれ、日本語が化ける。ERFFile.SetDescriptions を差し替え、説明を UTF-8 のバイト列を
    // 1 バイト 1 字にした形で入れておく（書き出す側が 1 字 1 バイトで書くので、結果が UTF-8 になる）
    internal static class ErfDesc
    {
        [DllImport("kernel32.dll")]
        private static extern bool VirtualProtect(IntPtr a, UIntPtr n, uint prot, out uint old);
        [DllImport("kernel32.dll")]
        private static extern IntPtr GetCurrentProcess();
        [DllImport("kernel32.dll")]
        private static extern bool FlushInstructionCache(IntPtr p, IntPtr a, UIntPtr n);

        private static FieldInfo s_list;
        private static Type s_lsType;
        private static PropertyInfo s_value, s_lang;

        public static void Install()
        {
            Assembly asm = typeof(OEIExoLocString).Assembly;
            Type erf = asm.GetType("OEIShared.IO.ERF.ERFFile");
            s_lsType = asm.GetType("OEIShared.IO.ERF.File.ERFLocalizedString");
            if (erf == null || s_lsType == null) { NWN2JPPlugin.LogS("erfdesc: type not found"); return; }
            s_list = erf.GetField("m_cLocalizedStrings", BindingFlags.NonPublic | BindingFlags.Instance);
            s_value = s_lsType.GetProperty("Value");
            s_lang = s_lsType.GetProperty("Language");
            MethodInfo target = erf.GetMethod("SetDescriptions", BindingFlags.Public | BindingFlags.Instance, null, new[] { typeof(OEIExoLocString) }, null);
            MethodInfo repl = typeof(ErfDesc).GetMethod("SetDescriptions", BindingFlags.NonPublic | BindingFlags.Static);
            if (s_list == null || s_value == null || s_lang == null || target == null || target.IsVirtual) { NWN2JPPlugin.LogS("erfdesc: member not found"); return; }
            RuntimeHelpers.PrepareMethod(target.MethodHandle);
            RuntimeHelpers.PrepareMethod(repl.MethodHandle);
            IntPtr t = target.MethodHandle.GetFunctionPointer();
            IntPtr r = repl.MethodHandle.GetFunctionPointer();
            // 前置きの飛び先（jmp rel32）があればたどる
            for (int i = 0; i < 4 && Marshal.ReadByte(t) == 0xE9; i++)
                t = new IntPtr(t.ToInt64() + 5 + Marshal.ReadInt32(t, 1));
            // mov rax, imm64 ; jmp rax
            byte[] code = new byte[12];
            code[0] = 0x48; code[1] = 0xB8;
            BitConverter.GetBytes(r.ToInt64()).CopyTo(code, 2);
            code[10] = 0xFF; code[11] = 0xE0;
            uint old;
            if (!VirtualProtect(t, new UIntPtr(12), 0x40, out old)) { NWN2JPPlugin.LogS("erfdesc: protect failed"); return; }
            Marshal.Copy(code, 0, t, 12);
            VirtualProtect(t, new UIntPtr(12), old, out old);
            FlushInstructionCache(GetCurrentProcess(), t, new UIntPtr(12));
            NWN2JPPlugin.LogS("erfdesc installed " + t.ToString("X") + " -> " + r.ToString("X"));
        }

        private static string Bytewise(string s)
        {
            if (string.IsNullOrEmpty(s)) return s;
            bool ascii = true;
            foreach (char c in s) if (c > 0x7F) { ascii = false; break; }
            if (ascii) return s;
            byte[] b = Encoding.UTF8.GetBytes(s);
            char[] ch = new char[b.Length];
            for (int i = 0; i < b.Length; i++) ch[i] = (char)b[i];
            return new string(ch);
        }

        // 元の SetDescriptions と同じ（言語ごとに説明を入れる）。値だけ UTF-8 のバイト列にする
        private static void SetDescriptions(object self, OEIExoLocString desc)
        {
            var list = (ArrayList)s_list.GetValue(self);
            list.Clear();
            foreach (BWLanguages.BWLanguage lang in Enum.GetValues(typeof(BWLanguages.BWLanguage))) {
                object ls = Activator.CreateInstance(s_lsType);
                s_value.SetValue(ls, Bytewise(desc[lang]), null);
                s_lang.SetValue(ls, lang, null);
                list.Add(ls);
            }
        }
    }
}

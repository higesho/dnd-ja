// 試験専用のプラグイン（配布しない）
// <ゲーム>\nwn2jp\tscmd.txt（UTF-8、1 行 1 命令）を 0.5 秒ごとに読んで実行し、結果を nwn2jp\tstest.log に書く
//   menus                 メニューとツールバーの項目を全部書き出す
//   menu <a>/<b>/<c>      メニューを名前でたどって押す（& と末尾の ... は無視、前方一致）
//   module                今のモジュールの名前・場所・区域を書き出す
//   prop <名前>           選んでいる物のプロパティを書き出す
using System;
using System.Collections;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;
using NWN2Toolset;
using NWN2Toolset.Plugins;
using TD.SandBar;
using ToolBar = TD.SandBar.ToolBar;
using Timer = System.Windows.Forms.Timer;

namespace NWN2JPTest
{
    public class NWN2JPTestPlugin : INWN2Plugin
    {
        private MenuButtonItem m_cMenuItem;
        private object m_cPreferences;
        private Timer m_cTimer;

        public string Name { get { return "NWN2JPTest"; } }
        public string DisplayName { get { return "NWN2JPTest"; } }
        public string MenuName { get { return "NWN2JPTest"; } }
        public MenuButtonItem PluginMenuItem { get { return m_cMenuItem; } }
        public object Preferences { get { return m_cPreferences; } set { m_cPreferences = value; } }
        public void Load(INWN2PluginHost cHost) { }
        public void Unload(INWN2PluginHost cHost) { }
        public void Shutdown(INWN2PluginHost cHost) { }

        static string Dir()
        {
            string dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            return Path.GetFullPath(Path.Combine(dir, @"..\..\nwn2jp"));
        }

        static void Log(string s)
        {
            try { File.AppendAllText(Path.Combine(Dir(), "tstest.log"), s + "\r\n", Encoding.UTF8); } catch (Exception) { }
        }

        public void Startup(INWN2PluginHost cHost)
        {
            m_cMenuItem = cHost.GetMenuForPlugin(this);
            m_cTimer = new Timer();
            m_cTimer.Interval = 500;
            m_cTimer.Tick += Tick;
            m_cTimer.Start();
            Log("test plugin started");
        }

        private bool m_bBusy;

        void Tick(object sender, EventArgs e)
        {
            if (m_bBusy) return;
            string p = Path.Combine(Dir(), "tscmd.txt");
            if (!File.Exists(p)) return;
            m_bBusy = true;
            string[] lines;
            try { lines = File.ReadAllLines(p, Encoding.UTF8); File.Delete(p); }
            catch (Exception) { m_bBusy = false; return; }
            m_bBusy = false;
            foreach (string l in lines) {
                string line = l.Trim();
                if (line.Length == 0) continue;
                Log("> " + line);
                try { Run(line); } catch (Exception ex) { Log("ERR " + ex); }
            }
        }

        static string Clean(string s)
        {
            if (s == null) return "";
            s = s.Replace("&&", "\u0001").Replace("&", "").Replace("\u0001", "&").Trim();
            if (s.EndsWith("...")) s = s.Substring(0, s.Length - 3);
            int k = s.IndexOf("(");
            if (k > 0 && s.EndsWith(")") && s.Length - k <= 4) s = s.Substring(0, k);
            return s.Trim();
        }

        static void Walk(Control c, ArrayList bars)
        {
            if (c is ToolBar) bars.Add(c);
            foreach (Control ch in c.Controls) Walk(ch, bars);
        }

        static void DumpItems(IEnumerable items, string path, StringBuilder sb)
        {
            foreach (object o in items) {
                var t = o as ToolbarItemBase;
                if (t == null) continue;
                string p = path + "/" + t.Text;
                sb.AppendLine(p + (t.Enabled ? "" : "  [無効]"));
                var mi = o as MenuItemBase;
                if (mi != null && mi.Items != null) DumpItems(mi.Items, p, sb);
            }
        }

        static ToolbarItemBase Find(IEnumerable items, string[] parts, int i)
        {
            foreach (object o in items) {
                var t = o as ToolbarItemBase;
                if (t == null) continue;
                string a = Clean(t.Text), b = Clean(parts[i]);
                if (a == b || (b.Length > 0 && a.StartsWith(b))) {
                    if (i == parts.Length - 1) return t;
                    var mi = o as MenuItemBase;
                    if (mi != null && mi.Items != null) {
                        var r = Find(mi.Items, parts, i + 1);
                        if (r != null) return r;
                    }
                }
            }
            return null;
        }

        // C# のファイルをその場でコンパイルし、static class T の static void Run(Action<string> log) を呼ぶ
        static void RunCs(string path)
        {
            string game = Path.GetDirectoryName(Path.GetFullPath(Path.Combine(Dir(), "x")));
            game = Path.GetDirectoryName(game);
            var prov = new Microsoft.CSharp.CSharpCodeProvider();
            var opt = new System.CodeDom.Compiler.CompilerParameters();
            opt.GenerateInMemory = true;
            opt.CompilerOptions = "/platform:x64";
            foreach (string r in new[] { "System.dll", "System.Core.dll", "System.Drawing.dll", "System.Windows.Forms.dll", "System.Xml.dll" })
                opt.ReferencedAssemblies.Add(r);
            foreach (string r in new[] { "NWN2Toolset64.dll", "OEIShared64.dll", "SandBar.dll", "OEILocalization64.dll", "GlacialTreeList64.dll", "QWhale.Editor64.dll" }) {
                string p = Path.Combine(game, r);
                if (File.Exists(p)) opt.ReferencedAssemblies.Add(p);
            }
            var res = prov.CompileAssemblyFromSource(opt, File.ReadAllText(path, Encoding.UTF8));
            if (res.Errors.HasErrors) {
                foreach (System.CodeDom.Compiler.CompilerError e in res.Errors) Log("CS " + e.Line + ": " + e.ErrorText);
                return;
            }
            var t = res.CompiledAssembly.GetType("T");
            var m = t.GetMethod("Run");
            Action<string> log = Log;
            m.Invoke(null, new object[] { log });
            Log("cs done");
        }

        void Run(string line)
        {
            string cmd = line, arg = "";
            int sp = line.IndexOf(' ');
            if (sp > 0) { cmd = line.Substring(0, sp); arg = line.Substring(sp + 1).Trim(); }
            var form = NWN2ToolsetMainForm.App;
            var bars = new ArrayList();
            Walk(form, bars);
            if (cmd == "menus") {
                var sb = new StringBuilder();
                foreach (ToolBar b in bars) {
                    sb.AppendLine("[" + b.Name + "]");
                    DumpItems(b.Items, "", sb);
                }
                Log(sb.ToString());
            } else if (cmd == "menu") {
                string[] parts = arg.Split('/');
                foreach (ToolBar b in bars) {
                    var t = Find(b.Items, parts, 0);
                    if (t != null) {
                        Log("activate " + t.Text);
                        form.BeginInvoke((MethodInvoker)delegate { t.PerformActivate(); });
                        return;
                    }
                }
                Log("not found");
            } else if (cmd == "module") {
                var m = form.Module;
                if (m == null) { Log("no module"); return; }
                Log("name=" + m.Name + " file=" + m.FileName + " loc=" + m.LocationType);
                foreach (object a in m.Areas.Values) Log("  area " + a);
            } else if (cmd == "cs") {
                RunCs(arg);
            } else {
                Log("unknown");
            }
        }
    }
}

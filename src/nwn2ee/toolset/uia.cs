// プロセス番号で指定したウインドウを UI オートメーションで操作する（前面ウインドウは使わない）
//   uia tree <pid> [深さ] [名前の一部]     要素の木を出す（種類 | 名前 | AutomationId | 位置）
//   uia invoke <pid> <名前> [n番目]        名前が一致する要素を押す（Invoke / ExpandCollapse / Select / Toggle の順に試す）
//   uia expand <pid> <名前> [n番目]        展開する
//   uia select <pid> <名前> [n番目]        選ぶ
//   uia settext <pid> <AutomationId または 名前> <文字>   値を入れる
//   uia max <pid>                          最大化
//   uia wins <pid>                         最上位ウインドウの一覧
//   名前の先頭に id: を付けると AutomationId で探す。win:<名前の一部> を第 2 引数の前に付けるとそのウインドウの中だけ探す
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Text;
using System.Windows.Automation;

class Uia
{
    static string Desc(AutomationElement e)
    {
        var c = e.Current;
        var r = c.BoundingRectangle;
        string rs = r.IsEmpty ? "-" : string.Format("{0},{1},{2},{3}", (int)r.X, (int)r.Y, (int)r.Width, (int)r.Height);
        return c.ControlType.ProgrammaticName.Replace("ControlType.", "") + " | " + c.Name + " | " + c.AutomationId + " | " + rs;
    }

    static List<AutomationElement> Tops(int pid)
    {
        var l = new List<AutomationElement>();
        var cond = new PropertyCondition(AutomationElement.ProcessIdProperty, pid);
        foreach (AutomationElement e in AutomationElement.RootElement.FindAll(TreeScope.Children, cond)) l.Add(e);
        return l;
    }

    static void Dump(AutomationElement e, int d, int max, string filt, StringBuilder sb)
    {
        string s = Desc(e);
        if (filt == null || s.IndexOf(filt, StringComparison.OrdinalIgnoreCase) >= 0)
            sb.AppendLine(new string(' ', d * 2) + s);
        if (d >= max) return;
        var w = TreeWalker.ControlViewWalker;
        AutomationElement ch;
        try { ch = w.GetFirstChild(e); } catch { return; }
        while (ch != null) {
            Dump(ch, d + 1, max, filt, sb);
            try { ch = w.GetNextSibling(ch); } catch { break; }
        }
    }

    static AutomationElement Find(List<AutomationElement> roots, string name, int nth)
    {
        Condition cond;
        if (name.StartsWith("id:")) cond = new PropertyCondition(AutomationElement.AutomationIdProperty, name.Substring(3));
        else cond = new PropertyCondition(AutomationElement.NameProperty, name);
        int k = 0;
        foreach (var r in roots) {
            foreach (AutomationElement e in r.FindAll(TreeScope.Subtree, cond)) {
                if (k++ == nth) return e;
            }
        }
        return null;
    }

    static int Main(string[] a)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        if (a.Length < 2) { Console.Error.WriteLine("usage: see source"); return 1; }
        string cmd = a[0];
        var args = new List<string>(a);
        args.RemoveAt(0);
        string win = null;
        if (args[0].StartsWith("win:")) { win = args[0].Substring(4); args.RemoveAt(0); }
        int pid = int.Parse(args[0]);
        var roots = Tops(pid);
        if (win != null) roots = roots.FindAll(e => e.Current.Name.IndexOf(win, StringComparison.OrdinalIgnoreCase) >= 0);
        if (roots.Count == 0) { Console.Error.WriteLine("no window"); return 2; }
        if (cmd == "wins") {
            foreach (var r in roots) Console.WriteLine(Desc(r) + " | hwnd=" + r.Current.NativeWindowHandle.ToString("X"));
            return 0;
        }
        if (cmd == "tree") {
            int depth = args.Count > 1 ? int.Parse(args[1]) : 6;
            string filt = args.Count > 2 ? args[2] : null;
            var sb = new StringBuilder();
            foreach (var r in roots) Dump(r, 0, depth, filt, sb);
            Console.Write(sb.ToString());
            return 0;
        }
        if (cmd == "max") {
            foreach (var r in roots) {
                object p;
                if (r.TryGetCurrentPattern(WindowPattern.Pattern, out p)) ((WindowPattern)p).SetWindowVisualState(WindowVisualState.Maximized);
            }
            return 0;
        }
        string target = args[1];
        int nth = 0;
        if (cmd != "settext" && args.Count > 2) nth = int.Parse(args[2]);
        var el = Find(roots, target, nth);
        if (el == null) { Console.Error.WriteLine("not found: " + target); return 3; }
        object pat;
        if (cmd == "settext") {
            if (el.TryGetCurrentPattern(ValuePattern.Pattern, out pat)) { ((ValuePattern)pat).SetValue(args[2]); Console.WriteLine("set"); return 0; }
            Console.Error.WriteLine("no ValuePattern"); return 4;
        }
        if (cmd == "expand") {
            if (el.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) { ((ExpandCollapsePattern)pat).Expand(); Console.WriteLine("expanded"); return 0; }
            Console.Error.WriteLine("no ExpandCollapse"); return 4;
        }
        if (cmd == "select") {
            if (el.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) { ((SelectionItemPattern)pat).Select(); Console.WriteLine("selected"); return 0; }
            Console.Error.WriteLine("no SelectionItem"); return 4;
        }
        if (cmd == "invoke") {
            if (el.TryGetCurrentPattern(InvokePattern.Pattern, out pat)) { ((InvokePattern)pat).Invoke(); Console.WriteLine("invoked"); return 0; }
            if (el.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) { ((ExpandCollapsePattern)pat).Expand(); Console.WriteLine("expanded"); return 0; }
            if (el.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) { ((SelectionItemPattern)pat).Select(); Console.WriteLine("selected"); return 0; }
            if (el.TryGetCurrentPattern(TogglePattern.Pattern, out pat)) { ((TogglePattern)pat).Toggle(); Console.WriteLine("toggled"); return 0; }
            Console.Error.WriteLine("no pattern"); return 4;
        }
        Console.Error.WriteLine("unknown command"); return 1;
    }
}

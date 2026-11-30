using System; using System.Windows.Forms; using NWN2Toolset;
public static class T {
  static Control Find(Control c) {
    if (c.Visible && c.GetType().Name.Contains("SyntaxEdit")) return c;
    foreach (Control ch in c.Controls) { var r = Find(ch); if (r != null) return r; }
    return null;
  }
  public static void Run(Action<string> log) {
    var ed = Find(NWN2ToolsetMainForm.App);
    if (ed == null) { log("no editor"); return; }
    ed.Text = string.Join("\r\n", new[] {
      "// 日本語のテスト",
      "void main()",
      "{",
      "    object oPC = GetEnteringObject();",
      "    if (!GetIsPC(oPC)) return;",
      "    object oNPC = GetObjectByTag(\"jp_guard\");",
      "    SendMessageToPC(oPC, \"ようこそ、日本語の区域へ。\" + GetName(oNPC) + \" がいます。\");",
      "    AssignCommand(oNPC, ActionStartConversation(oPC));",
      "}", "" });
    log("text set: " + ed.Text.Length);
  }
}

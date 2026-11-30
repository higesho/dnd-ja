using System; using System.Collections; using System.Reflection; using NWN2Toolset; using NWN2Toolset.NWN2.Data;
public static class T {
  public static void Run(Action<string> log) {
    var app = NWN2ToolsetMainForm.App;
    var m = app.Module;
    string what = System.IO.File.ReadAllText(@"L:\Games\GOG\TocaRaceDriver3\NWN2 Enhanced Edition\jp_work\toolset\tests\show_arg.txt").Trim();
    object target = null;
    if (what == "area") foreach (DictionaryEntry e in (IDictionary)m.Areas) target = e.Value;
    if (what == "conv") foreach (DictionaryEntry e in (IDictionary)m.Conversations) target = e.Value;
    if (what == "script") foreach (DictionaryEntry e in (IDictionary)m.Scripts) target = e.Value;
    foreach (var mi in typeof(NWN2ToolsetMainForm).GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)) {
      if (mi.Name != "ShowResource") continue;
      var ps = mi.GetParameters();
      log("ShowResource(" + (ps.Length > 0 ? ps[0].ParameterType.Name : "") + (ps.Length > 1 ? "," + ps[1].ParameterType.Name : "") + ")");
      if (ps.Length == 1 && ps[0].ParameterType.IsInstanceOfType(target)) { mi.Invoke(app, new[] { target }); log("shown " + what); return; }
    }
    // 予備: OpenViewer など
    foreach (var mi in typeof(NWN2ToolsetMainForm).GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance))
      if (mi.Name.Contains("Viewer") || mi.Name.Contains("Open")) log("  m " + mi.Name + "(" + mi.GetParameters().Length + ")");
  }
}

using System; using System.Reflection; using NWN2Toolset;
public static class T {
  public static void Run(Action<string> log) {
    var m = NWN2ToolsetMainForm.App.Module;
    foreach (var p in m.GetType().GetProperties(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)) {
      string n = p.Name;
      if (n.Contains("Dir") || n.Contains("Path") || n.Contains("Temp") || n.Contains("Repos") || n.Contains("File")) {
        object v = null; try { v = p.GetValue(m, null); } catch (Exception e) { v = "ERR " + e.GetType().Name; }
        log(n + " = " + v);
        if (v != null && n.Contains("Repos")) {
          foreach (var q in v.GetType().GetProperties()) {
            if (q.GetIndexParameters().Length > 0) continue;
            object w = null; try { w = q.GetValue(v, null); } catch (Exception) { }
            log("   ." + q.Name + " = " + w);
          }
        }
      }
    }
  }
}

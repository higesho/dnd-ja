using System; using System.IO; using System.Reflection; using NWN2Toolset;
public static class T {
  public static void Run(Action<string> log) {
    var m = NWN2ToolsetMainForm.App.Module;
    var c = typeof(NWN2ToolsetMainForm).GetProperty("Compiler", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.Instance);
    object comp = c.GetValue(c.GetGetMethod(true).IsStatic ? null : NWN2ToolsetMainForm.App, null);
    log("compiler " + comp.GetType().FullName);
    foreach (var mi in comp.GetType().GetMethods()) if (mi.Name.Contains("Compile")) {
      string s = mi.Name + "(";
      foreach (var p in mi.GetParameters()) s += p.ParameterType.Name + " " + p.Name + ", ";
      log("  " + mi.ReturnType.Name + " " + s + ")");
    }
    string dir = m.TempDirectory;
    var cf = comp.GetType().GetMethod("CompileFile");
    object r = cf.Invoke(comp, new object[] { "script1", dir });
    log("result = " + r);
    foreach (var f in Directory.GetFiles(dir, "script1.*")) log("  " + f + " " + new FileInfo(f).Length + " " + File.GetLastWriteTime(f));
  }
}

using System; using System.Collections; using NWN2Toolset;
public static class T {
  public static void Run(Action<string> log) {
    var m = NWN2ToolsetMainForm.App.Module;
    foreach (DictionaryEntry e in (IDictionary)m.Areas) log("area " + e.Key);
    foreach (DictionaryEntry e in (IDictionary)m.Conversations) log("conv " + e.Key);
    foreach (DictionaryEntry e in (IDictionary)m.Scripts) log("script " + e.Key);
    log("lang " + OEIShared.Utils.BWLanguages.CurrentLanguage);
  }
}

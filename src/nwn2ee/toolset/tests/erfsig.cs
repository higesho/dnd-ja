using System; using System.Reflection; using System.Runtime.CompilerServices; using System.Runtime.InteropServices;
public static class T {
  public static void Run(Action<string> log) {
    var asm = typeof(OEIShared.Utils.CommonUtils).Assembly;
    var erf = asm.GetType("OEIShared.IO.ERF.ERFFile");
    var m = erf.GetMethod("SetDescriptions", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
    string s = m.ToString() + " virtual=" + m.IsVirtual;
    log(s);
    foreach (var f in erf.GetFields(BindingFlags.NonPublic | BindingFlags.Instance)) log("  field " + f.FieldType.Name + " " + f.Name);
    var ls = asm.GetType("OEIShared.IO.ERF.File.ERFLocalizedString");
    log("ls " + ls + " public=" + ls.IsPublic);
    foreach (var c in ls.GetConstructors(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)) log("  ctor " + c + " pub=" + c.IsPublic);
    foreach (var p in ls.GetProperties()) log("  prop " + p.PropertyType.FullName + " " + p.Name);
    RuntimeHelpers.PrepareMethod(m.MethodHandle);
    IntPtr fp = m.MethodHandle.GetFunctionPointer();
    byte[] b = new byte[24]; Marshal.Copy(fp, b, 0, 24);
    log("fp " + fp.ToString("X") + " " + BitConverter.ToString(b));
  }
}

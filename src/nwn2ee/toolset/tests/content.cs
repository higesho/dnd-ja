using System;
using System.Collections;
using System.Reflection;
using NWN2Toolset;
using NWN2Toolset.NWN2.Data;
using NWN2Toolset.NWN2.Data.Blueprints;
using NWN2Toolset.NWN2.Data.Instances;
using NWN2Toolset.NWN2.Data.Templates;
using NWN2Toolset.NWN2.Data.ConversationData;
using OEIShared.Utils;

public static class T
{
    static object Get(object o, string p) { return o.GetType().GetProperty(p).GetValue(o, null); }
    static void Set(object o, string p, object v) { o.GetType().GetProperty(p).SetValue(o, v, null); }

    static void Loc(OEIExoLocString s, string text)
    {
        s.ClearStringRef();
        s[BWLanguages.CurrentLanguage] = text;
    }

    public static void Run(Action<string> log)
    {
        var m = NWN2ToolsetMainForm.App.Module;
        var mi = m.ModuleInfo;
        Loc(mi.Name, "日本語テスト");
        Loc(mi.Description, "ツールセットで日本語を入力して作った試験用のモジュールです。");
        log("module name set");

        NWN2GameArea area = null;
        foreach (DictionaryEntry e in (IDictionary)m.Areas) area = (NWN2GameArea)e.Value;
        Loc(area.DisplayName, "日本語の区域");
        NWN2GameScript script = null;
        foreach (DictionaryEntry e in (IDictionary)m.Scripts) script = (NWN2GameScript)e.Value;
        area.OnClientEnterScript = script.Resource;
        log("area " + area.Name + " script " + script.Name);

        // 会話: NPC の台詞と、それへの返事
        NWN2GameConversation conv = null;
        foreach (DictionaryEntry e in (IDictionary)m.Conversations) conv = (NWN2GameConversation)e.Value;
        if (conv.StartingList.Count > 0) { log("conv already filled"); goto creature; }
        var entry = conv.InsertChild(null);
        Loc(entry.Line.Text, "よく来たな、旅の者。この洞窟は危ないぞ。");
        var reply = conv.InsertChild(entry);
        Loc(reply.Line.Text, "ありがとう、気をつけるよ。");
        log("conv " + conv.Name + " entries " + conv.StartingList.Count);

    creature:
        // クリーチャー
        INWN2Blueprint bp = null;
        foreach (INWN2Blueprint b in NWN2GlobalBlueprintManager.Instance.Creatures) {
            string r = b.ResourceName.ToString();
            if (r.StartsWith("c_human") || r.StartsWith("n_commoner") || r.Contains("commoner")) { bp = b; break; }
        }
        if (bp == null) foreach (INWN2Blueprint b in NWN2GlobalBlueprintManager.Instance.Creatures) { bp = b; break; }
        log("blueprint " + bp.ResourceName);
        var inst = NWN2GlobalBlueprintManager.CreateInstanceFromBlueprint(bp);
        var cr = (NWN2CreatureInstance)inst;
        Loc(cr.FirstName, "洞窟番の");
        Loc(cr.LastName, "ゴロウ");
        cr.Tag = "jp_guard";
        var cp = cr.GetType().GetProperty("Conversation");
        if (cp != null) cp.SetValue(cr, conv.Resource, null); else log("no Conversation property");

        // 区域のまん中に開始位置とクリーチャーを置く
        object bb = area.GetBoundsOfArea();
        object bmin = Get(bb, "Min"), bmax = Get(bb, "Max");
        Type vt = bmin.GetType();
        Func<object, string, float> F = (o, f) => (float)vt.GetField(f).GetValue(o);
        float cx = (F(bmin, "X") + F(bmax, "X")) / 2, cy = (F(bmin, "Y") + F(bmax, "Y")) / 2;
        log("bounds " + bmin + " - " + bmax);
        mi.EntryArea = (OEIShared.IO.IResourceEntry)area.AreaResource;
        Set(mi, "EntryPosition", Activator.CreateInstance(vt, cx, cy, 0f));
        object v2 = Activator.CreateInstance(vt, cx + 3, cy + 3, 0f);
        Set(cr, "Position", Activator.CreateInstance(typeof(Vector3Ser), v2));
        area.AddInstance(inst);
        log("creature placed: " + cr.FirstName[BWLanguages.CurrentLanguage] + cr.LastName[BWLanguages.CurrentLanguage]);
    }
}

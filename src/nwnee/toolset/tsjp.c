#define _CRT_SECURE_NO_WARNINGS
/*
 * Neverwinter Nights EE ツールセット（nwtoolset.exe、32 ビット）日本語化 glu32.dll
 * - bin\win32 に置く（システムの glu32.dll の代理）。ゲーム本体（64 ビット）はこの DLL を読まない
 * - nwnjp フォルダがあるときだけ働く
 * 1) 文字コード: ツールセットの中の「ANSI の文字列」を UTF-8 として扱う（ゲームの日本語化と同じ）
 *    GetACP を 65001 に見せ、CP_ACP/932 の変換を UTF-8 にし、パスを受け渡す A の関数を W に橋渡しする
 * 2) lang\en\data\dialog.tlk / dialogf.tlk を nwnjp\dialog_ts.tlk（なければ nwnjp\dialog.tlk）に読み替える
 * 3) 入力された文字列から 0x7F〜0xA0 の字を取り除く処理を外し、UTF-8 の日本語が壊れないようにする
 * 4) スクリプト・エディターなど等幅の欄は 1 文字 1 桁で並べ、日本語の字は 1 桁に収まる細い字で描く
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <shellapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

void glu_init(void);

static wchar_t g_dir[MAX_PATH];
static FILE *g_log;
static CRITICAL_SECTION g_cs;
static UINT g_realACP;
/* UTF-8 でない文字列（英語版の原作のデータ）は cp1252 として読む */
#define OLD_CP 1252

static void tlog(const char *fmt, ...)
{
    va_list ap;
    if (!g_log) return;
    EnterCriticalSection(&g_cs);
    va_start(ap, fmt);
    vfprintf(g_log, fmt, ap);
    va_end(ap);
    fputc('\n', g_log);
    fflush(g_log);
    LeaveCriticalSection(&g_cs);
}

static int patch_iat(HMODULE mod, const char *dll, const char *name, void *fn, void **orig)
{
    BYTE *b = (BYTE *)mod;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    IMAGE_IMPORT_DESCRIPTOR *d;
    int n = 0;
    if (!dd->VirtualAddress) return 0;
    for (d = (IMAGE_IMPORT_DESCRIPTOR *)(b + dd->VirtualAddress); d->Name; d++) {
        IMAGE_THUNK_DATA *ot, *t;
        if (_stricmp((char *)(b + d->Name), dll)) continue;
        ot = (IMAGE_THUNK_DATA *)(b + (d->OriginalFirstThunk ? d->OriginalFirstThunk : d->FirstThunk));
        t = (IMAGE_THUNK_DATA *)(b + d->FirstThunk);
        for (; ot->u1.AddressOfData; ot++, t++) {
            IMAGE_IMPORT_BY_NAME *ibn;
            DWORD op;
            if (IMAGE_SNAP_BY_ORDINAL(ot->u1.Ordinal)) continue;
            ibn = (IMAGE_IMPORT_BY_NAME *)(b + ot->u1.AddressOfData);
            if (strcmp((char *)ibn->Name, name)) continue;
            if (orig && !*orig) *orig = (void *)t->u1.Function;
            VirtualProtect(&t->u1.Function, sizeof(void *), PAGE_READWRITE, &op);
            t->u1.Function = (ULONG_PTR)fn;
            VirtualProtect(&t->u1.Function, sizeof(void *), op, &op);
            n++;
        }
    }
    return n;
}

/* 遅れて読む関数（delay import）の表も書き換える */
static int patch_delay(HMODULE mod, const char *dll, const char *name, void *fn)
{
    BYTE *b = (BYTE *)mod;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT];
    IMAGE_DELAYLOAD_DESCRIPTOR *d;
    int n = 0;
    if (!dd->VirtualAddress) return 0;
    for (d = (IMAGE_DELAYLOAD_DESCRIPTOR *)(b + dd->VirtualAddress); d->DllNameRVA; d++) {
        IMAGE_THUNK_DATA *ot, *t;
        if (!(d->Attributes.AllAttributes & 1)) continue;
        if (_stricmp((char *)(b + d->DllNameRVA), dll)) continue;
        ot = (IMAGE_THUNK_DATA *)(b + d->ImportNameTableRVA);
        t = (IMAGE_THUNK_DATA *)(b + d->ImportAddressTableRVA);
        for (; ot->u1.AddressOfData; ot++, t++) {
            IMAGE_IMPORT_BY_NAME *ibn;
            DWORD op;
            if (IMAGE_SNAP_BY_ORDINAL(ot->u1.Ordinal)) continue;
            ibn = (IMAGE_IMPORT_BY_NAME *)(b + ot->u1.AddressOfData);
            if (strcmp((char *)ibn->Name, name)) continue;
            VirtualProtect(&t->u1.Function, sizeof(void *), PAGE_READWRITE, &op);
            t->u1.Function = (ULONG_PTR)fn;
            VirtualProtect(&t->u1.Function, sizeof(void *), op, &op);
            n++;
        }
    }
    return n;
}

/* ---- UTF-8 と UTF-16 ---- */
static int u8w(const char *s, wchar_t *w, int wn)
{
    if (!s) return 0;
    return MultiByteToWideChar(CP_UTF8, 0, s, -1, w, wn);
}

static int wu8(const wchar_t *w, char *s, int sn)
{
    int r;
    if (!w) return 0;
    r = WideCharToMultiByte(CP_UTF8, 0, w, -1, s, sn, NULL, NULL);
    if (!r && sn > 0) s[0] = 0;
    return r;
}

/* 中身が正しい UTF-8 か（そうでなければ元の ANSI として扱う） */
static int valid_u8(const char *s, int n)
{
    return MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, n, NULL, 0) > 0 || n == 0;
}

static UINT map_cp(UINT cp)
{
    if (cp == CP_ACP || cp == CP_THREAD_ACP || cp == g_realACP) return CP_UTF8;
    return cp;
}

/* ---- 文字コードの関数 ---- */
static UINT WINAPI my_GetACP(void) { return CP_UTF8; }

typedef BOOL (WINAPI *GCPI)(UINT, LPCPINFO);
static GCPI o_GetCPInfo;
static BOOL WINAPI my_GetCPInfo(UINT cp, LPCPINFO ci) { return o_GetCPInfo(map_cp(cp), ci); }

typedef int (WINAPI *MBTWC)(UINT, DWORD, LPCCH, int, LPWSTR, int);
typedef int (WINAPI *WCTMB)(UINT, DWORD, LPCWCH, int, LPSTR, int, LPCCH, LPBOOL);
static MBTWC o_MB;
static WCTMB o_WC;

static int WINAPI my_MB(UINT cp, DWORD fl, LPCCH s, int n, LPWSTR w, int wn)
{
    UINT m = map_cp(cp);
    if (m == CP_UTF8 && cp != CP_UTF8) {
        /* UTF-8 として正しくない（昔の ANSI の）文字列は元の文字コードで読む */
        if (s && !valid_u8(s, n)) return o_MB(OLD_CP, fl & ~(MB_PRECOMPOSED | MB_COMPOSITE | MB_USEGLYPHCHARS | MB_ERR_INVALID_CHARS), s, n, w, wn);
        fl &= ~(MB_PRECOMPOSED | MB_COMPOSITE | MB_USEGLYPHCHARS);
    }
    return o_MB(m, fl, s, n, w, wn);
}

static int WINAPI my_WC(UINT cp, DWORD fl, LPCWCH s, int n, LPSTR a, int an, LPCCH d, LPBOOL u)
{
    UINT m = map_cp(cp);
    if (m == CP_UTF8 && cp != CP_UTF8) {
        fl &= WC_ERR_INVALID_CHARS;
        if (u) *u = FALSE;
        return o_WC(CP_UTF8, fl, s, n, a, an, NULL, NULL);
    }
    return o_WC(m, fl, s, n, a, an, d, u);
}

/* 大文字・小文字（ASCII だけを変える。UTF-8 の途中を壊さない） */
static DWORD WINAPI my_CharUpperBuffA(LPSTR s, DWORD n)
{
    DWORD i;
    for (i = 0; i < n; i++) if (s[i] >= 'a' && s[i] <= 'z') s[i] -= 32;
    return n;
}

static DWORD WINAPI my_CharLowerBuffA(LPSTR s, DWORD n)
{
    DWORD i;
    for (i = 0; i < n; i++) if (s[i] >= 'A' && s[i] <= 'Z') s[i] += 32;
    return n;
}

/* ---- パスの受け渡し（UTF-8 ⇔ W） ---- */
#define WP 1024

/* dialog.tlk の読み替え */
static int redirect_tlk(const wchar_t *p, wchar_t *out)
{
    const wchar_t *f = wcsrchr(p, L'\\'), *f2 = wcsrchr(p, L'/');
    wchar_t low[WP];
    size_t i;
    if (f2 > f) f = f2;
    if (!f) return 0;
    f++;
    if (_wcsicmp(f, L"dialog.tlk") && _wcsicmp(f, L"dialogf.tlk")) return 0;
    for (i = 0; p[i] && i < WP - 1; i++) low[i] = p[i] == L'/' ? L'\\' : towlower(p[i]);
    low[i] = 0;
    if (!wcsstr(low, L"\\lang\\en\\data\\")) return 0;
    /* ツールセット用の TLK（画面に合わせた直し入り）があればそれを、なければゲーム用を使う */
    swprintf_s(out, WP, L"%s\\dialog_ts.tlk", g_dir);
    if (GetFileAttributesW(out) != INVALID_FILE_ATTRIBUTES) return 1;
    swprintf_s(out, WP, L"%s\\dialog.tlk", g_dir);
    if (GetFileAttributesW(out) == INVALID_FILE_ATTRIBUTES) return 0;
    return 1;
}

typedef HANDLE (WINAPI *CFA)(LPCSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
/* 試験用: ツールセットが TLK のどこを読むか記録する（nwnjp\debug.txt があるときだけ） */
static HANDLE g_tlkh[8];
static int g_ntlkh;
static FILE *g_tlkLog;

static int is_tlkh(HANDLE h)
{
    int i;
    for (i = 0; i < g_ntlkh; i++) if (g_tlkh[i] == h) return 1;
    return 0;
}

static BOOL WINAPI my_ReadFile(HANDLE h, LPVOID b, DWORD n, LPDWORD got, LPOVERLAPPED ov)
{
    if (g_ntlkh && is_tlkh(h)) {
        LARGE_INTEGER z, pos;
        z.QuadPart = 0;
        SetFilePointerEx(h, z, &pos, FILE_CURRENT);
        if (!g_tlkLog) {
            wchar_t lp[MAX_PATH];
            swprintf(lp, MAX_PATH, L"%s\\tlkreads.txt", g_dir);
            g_tlkLog = _wfopen(lp, L"a");
        }
        if (g_tlkLog) { fprintf(g_tlkLog, "%lld %lu\n", pos.QuadPart, n); fflush(g_tlkLog); }
    }
    return ReadFile(h, b, n, got, ov);
}

static HANDLE WINAPI my_CreateFileA(LPCSTR p, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD c, DWORD f, HANDLE t)
{
    wchar_t w[WP], r[WP];
    u8w(p, w, WP);
    if (redirect_tlk(w, r)) {
        HANDLE h = CreateFileW(r, a, s, sa, c, f, t);
        tlog("tlk %s -> %p", p, h);
        if (g_log && g_ntlkh < 8) g_tlkh[g_ntlkh++] = h;
        return h;
    }
    return CreateFileW(w, a, s, sa, c, f, t);
}

static BOOL WINAPI my_CopyFileA(LPCSTR a, LPCSTR b, BOOL f)
{
    wchar_t wa[WP], wb[WP];
    u8w(a, wa, WP);
    u8w(b, wb, WP);
    return CopyFileW(wa, wb, f);
}

static BOOL WINAPI my_CreateDirectoryA(LPCSTR p, LPSECURITY_ATTRIBUTES sa)
{
    wchar_t w[WP];
    u8w(p, w, WP);
    return CreateDirectoryW(w, sa);
}

static BOOL WINAPI my_RemoveDirectoryA(LPCSTR p)
{
    wchar_t w[WP];
    u8w(p, w, WP);
    return RemoveDirectoryW(w);
}

static BOOL WINAPI my_DeleteFileA(LPCSTR p)
{
    wchar_t w[WP];
    u8w(p, w, WP);
    return DeleteFileW(w);
}

static DWORD WINAPI my_GetFileAttributesA(LPCSTR p)
{
    wchar_t w[WP];
    u8w(p, w, WP);
    return GetFileAttributesW(w);
}

static BOOL WINAPI my_SetFileAttributesA(LPCSTR p, DWORD a)
{
    wchar_t w[WP];
    u8w(p, w, WP);
    return SetFileAttributesW(w, a);
}

static BOOL WINAPI my_SetCurrentDirectoryA(LPCSTR p)
{
    wchar_t w[WP];
    u8w(p, w, WP);
    return SetCurrentDirectoryW(w);
}

/* W で得た文字列を UTF-8 で返す（A の関数の約束どおり、足りなければ要る大きさを返す） */
static DWORD ret_u8(const wchar_t *w, DWORD wlen, LPSTR out, DWORD n)
{
    char tmp[WP * 3];
    int k;
    if (!wlen) return 0;
    k = WideCharToMultiByte(CP_UTF8, 0, w, -1, tmp, sizeof tmp, NULL, NULL);
    if (k <= 0) return 0;
    if ((DWORD)k > n) return (DWORD)k;
    memcpy(out, tmp, k);
    return (DWORD)k - 1;
}

static DWORD WINAPI my_GetCurrentDirectoryA(DWORD n, LPSTR out)
{
    wchar_t w[WP];
    DWORD r = GetCurrentDirectoryW(WP, w);
    return ret_u8(w, r, out, n);
}

static DWORD WINAPI my_GetFullPathNameA(LPCSTR p, DWORD n, LPSTR out, LPSTR *fp)
{
    wchar_t w[WP], f[WP];
    DWORD r, k;
    u8w(p, w, WP);
    r = GetFullPathNameW(w, WP, f, NULL);
    k = ret_u8(f, r, out, n);
    if (fp && k && k < n) {
        char *q = strrchr(out, '\\');
        *fp = q ? q + 1 : out;
    }
    return k;
}

static DWORD WINAPI my_GetModuleFileNameA(HMODULE h, LPSTR out, DWORD n)
{
    wchar_t w[WP];
    DWORD r = GetModuleFileNameW(h, w, WP);
    char tmp[WP * 3];
    int k;
    if (!r) return 0;
    k = WideCharToMultiByte(CP_UTF8, 0, w, -1, tmp, sizeof tmp, NULL, NULL);
    if (k <= 0) return 0;
    if ((DWORD)k > n) {
        if (n) { memcpy(out, tmp, n - 1); out[n - 1] = 0; }
        SetLastError(ERROR_INSUFFICIENT_BUFFER);
        return n;
    }
    memcpy(out, tmp, k);
    return (DWORD)k - 1;
}

static void fd_w2a(const WIN32_FIND_DATAW *w, WIN32_FIND_DATAA *a)
{
    a->dwFileAttributes = w->dwFileAttributes;
    a->ftCreationTime = w->ftCreationTime;
    a->ftLastAccessTime = w->ftLastAccessTime;
    a->ftLastWriteTime = w->ftLastWriteTime;
    a->nFileSizeHigh = w->nFileSizeHigh;
    a->nFileSizeLow = w->nFileSizeLow;
    a->dwReserved0 = w->dwReserved0;
    a->dwReserved1 = w->dwReserved1;
    wu8(w->cFileName, a->cFileName, MAX_PATH);
    wu8(w->cAlternateFileName, a->cAlternateFileName, 14);
}

static HANDLE WINAPI my_FindFirstFileA(LPCSTR p, LPWIN32_FIND_DATAA fd)
{
    wchar_t w[WP];
    WIN32_FIND_DATAW fw;
    HANDLE h;
    u8w(p, w, WP);
    h = FindFirstFileW(w, &fw);
    if (h != INVALID_HANDLE_VALUE) fd_w2a(&fw, fd);
    return h;
}

static BOOL WINAPI my_FindNextFileA(HANDLE h, LPWIN32_FIND_DATAA fd)
{
    WIN32_FIND_DATAW fw;
    if (!FindNextFileW(h, &fw)) return FALSE;
    fd_w2a(&fw, fd);
    return TRUE;
}

static DWORD WINAPI my_GetPrivateProfileStringA(LPCSTR sec, LPCSTR key, LPCSTR def, LPSTR out, DWORD n, LPCSTR file)
{
    wchar_t ws[256], wk[256], wd[1024], wf[WP], *wo;
    DWORD r, k = 0;
    if (!n) return 0;
    wo = (wchar_t *)malloc(sizeof(wchar_t) * (n + 1));
    if (sec) u8w(sec, ws, 256);
    if (key) u8w(key, wk, 256);
    if (def) u8w(def, wd, 1024);
    u8w(file, wf, WP);
    r = GetPrivateProfileStringW(sec ? ws : NULL, key ? wk : NULL, def ? wd : NULL, wo, n, wf);
    if (!sec || !key) {
        /* 区切りが NUL の一覧。項目名は ASCII なのでそのまま縮める */
        for (k = 0; k < r && k < n; k++) out[k] = (char)wo[k];
        if (k < n) out[k] = 0;
        if (k + 1 < n) out[k + 1] = 0;
    } else {
        int m = WideCharToMultiByte(CP_UTF8, 0, wo, r, out, n - 1, NULL, NULL);
        if (m < 0) m = 0;
        out[m] = 0;
        k = (DWORD)m;
    }
    free(wo);
    return k;
}

static BOOL WINAPI my_WritePrivateProfileStringA(LPCSTR sec, LPCSTR key, LPCSTR val, LPCSTR file)
{
    wchar_t ws[256], wk[256], *wv = NULL, wf[WP];
    BOOL r;
    int n;
    if (sec) u8w(sec, ws, 256);
    if (key) u8w(key, wk, 256);
    if (val) {
        n = u8w(val, NULL, 0);
        wv = (wchar_t *)malloc(sizeof(wchar_t) * (n + 1));
        u8w(val, wv, n + 1);
    }
    u8w(file, wf, WP);
    r = WritePrivateProfileStringW(sec ? ws : NULL, key ? wk : NULL, wv, wf);
    free(wv);
    return r;
}

static HRESULT WINAPI my_SHGetFolderPathA(HWND h, int csidl, HANDLE t, DWORD f, LPSTR out)
{
    wchar_t w[MAX_PATH];
    HRESULT r = SHGetFolderPathW(h, csidl, t, f, w);
    if (SUCCEEDED(r)) wu8(w, out, MAX_PATH);
    return r;
}

static int WINAPI my_SHCreateDirectoryExA(HWND h, LPCSTR p, const SECURITY_ATTRIBUTES *sa)
{
    wchar_t w[WP];
    u8w(p, w, WP);
    return SHCreateDirectoryExW(h, w, sa);
}

static BOOL WINAPI my_SHGetPathFromIDListA(PCIDLIST_ABSOLUTE id, LPSTR out)
{
    wchar_t w[MAX_PATH];
    BOOL r = SHGetPathFromIDListW(id, w);
    if (r) wu8(w, out, MAX_PATH);
    return r;
}

static UINT WINAPI my_DragQueryFileA(HDROP h, UINT i, LPSTR out, UINT n)
{
    wchar_t w[WP];
    char tmp[WP * 3];
    UINT r;
    if (i == 0xFFFFFFFF) return DragQueryFileW(h, i, NULL, 0);
    r = DragQueryFileW(h, i, w, WP);
    if (!r) return 0;
    wu8(w, tmp, sizeof tmp);
    if (!out) return (UINT)strlen(tmp);
    lstrcpynA(out, tmp, n);
    return (UINT)strlen(out);
}

static HINSTANCE WINAPI my_ShellExecuteA(HWND h, LPCSTR op, LPCSTR file, LPCSTR par, LPCSTR dir, INT show)
{
    wchar_t wo[64], wf[WP], wp[WP], wd[WP];
    if (op) u8w(op, wo, 64);
    if (file) u8w(file, wf, WP);
    if (par) u8w(par, wp, WP);
    if (dir) u8w(dir, wd, WP);
    return ShellExecuteW(h, op ? wo : NULL, file ? wf : NULL, par ? wp : NULL, dir ? wd : NULL, show);
}

/* ---- 画面に出す A の関数 ---- */
static wchar_t *dupw(const char *s)
{
    int n;
    wchar_t *w;
    if (!s) return NULL;
    n = MultiByteToWideChar(CP_UTF8, 0, s, -1, NULL, 0);
    if (n <= 0 || !valid_u8(s, -1)) {
        n = MultiByteToWideChar(OLD_CP, 0, s, -1, NULL, 0);
        w = (wchar_t *)malloc(sizeof(wchar_t) * (n + 1));
        MultiByteToWideChar(OLD_CP, 0, s, -1, w, n + 1);
        return w;
    }
    w = (wchar_t *)malloc(sizeof(wchar_t) * (n + 1));
    MultiByteToWideChar(CP_UTF8, 0, s, -1, w, n + 1);
    return w;
}

static int WINAPI my_MessageBoxA(HWND h, LPCSTR t, LPCSTR c, UINT f)
{
    wchar_t *wt = dupw(t), *wc = dupw(c);
    int r = MessageBoxW(h, wt, wc, f);
    free(wt);
    free(wc);
    return r;
}

/* 等幅の欄（スクリプト・エディターなど）は 1 文字 1 桁で並べる。日本語の字は 1 桁に収まる細い字で描く */
static HFONT g_narrowFont;
static LONG g_narrowH, g_narrowW;

static HFONT narrow_font(LONG h, LONG cw)
{
    if (g_narrowFont && g_narrowH == h && g_narrowW == cw) return g_narrowFont;
    if (g_narrowFont) DeleteObject(g_narrowFont);
    g_narrowFont = CreateFontW(-(h * 9 / 10), (cw + 1) / 2, 0, 0, FW_NORMAL, 0, 0, 0, SHIFTJIS_CHARSET,
                               OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, DEFAULT_QUALITY,
                               FIXED_PITCH | FF_MODERN, L"MS Gothic");
    g_narrowH = h;
    g_narrowW = cw;
    return g_narrowFont;
}

static int is_wide(wchar_t c)
{
    return c >= 0x1100 && !(c >= 0xFF61 && c <= 0xFF9F);
}

static BOOL WINAPI my_TextOutA(HDC dc, int x, int y, LPCSTR s, int n)
{
    wchar_t w[2048];
    int k, i, hi = 0;
    TEXTMETRICW tm;
    if (!s || n <= 0) return TextOutA(dc, x, y, s, n);
    for (i = 0; i < n; i++) if ((BYTE)s[i] >= 0x80) { hi = 1; break; }
    if (!hi) return TextOutA(dc, x, y, s, n);
    /* 文字数を長さとして渡してくる所がある（UTF-8 ではバイト数が足りない）。
       NUL までの全体の文字数が n と同じなら全体を描く */
    {
        int len = (int)strnlen(s, 8192);
        if (len > n && len < 8192) {
            int wl = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, len, NULL, 0);
            if (wl == n) n = len;
        }
    }
    k = MultiByteToWideChar(CP_UTF8, 0, s, n, w, 2048);
    if (k <= 0) return TextOutA(dc, x, y, s, n);
    if (GetTextMetricsW(dc, &tm) && !(tm.tmPitchAndFamily & TMPF_FIXED_PITCH)) {
        /* 等幅: ASCII などはそのまま 1 桁ずつ、日本語は細い字で 1 桁に */
        INT dx[2048];
        LONG cw = tm.tmAveCharWidth;
        UINT align = GetTextAlign(dc);
        int j, cx = x;
        if (align & TA_UPDATECP) return TextOutW(dc, x, y, w, k);
        for (i = 0; i < k; i++) dx[i] = cw;
        for (i = 0; i < k; i = j) {
            int wide = is_wide(w[i]);
            for (j = i + 1; j < k && is_wide(w[j]) == wide; j++) {}
            if (wide) {
                HFONT old = (HFONT)SelectObject(dc, narrow_font(tm.tmHeight, cw));
                TEXTMETRICW t2;
                int yy = y;
                if (GetTextMetricsW(dc, &t2) && (align & (TA_BASELINE | TA_BOTTOM)) == 0)
                    yy = y + (tm.tmAscent - t2.tmAscent);
                ExtTextOutW(dc, cx, yy, 0, NULL, w + i, j - i, dx + i);
                SelectObject(dc, old);
            } else
                ExtTextOutW(dc, cx, y, 0, NULL, w + i, j - i, dx + i);
            cx += cw * (j - i);
        }
        return TRUE;
    }
    return TextOutW(dc, x, y, w, k);
}

typedef LRESULT (WINAPI *SMA)(HWND, UINT, WPARAM, LPARAM);
static SMA o_SendMessageA;
static LRESULT WINAPI my_SendMessageA(HWND h, UINT m, WPARAM wp, LPARAM lp)
{
    switch (m) {
    case WM_SETTEXT: case EM_REPLACESEL: case CB_ADDSTRING: case CB_INSERTSTRING:
    case LB_ADDSTRING: case LB_INSERTSTRING: case CB_SELECTSTRING: case LB_SELECTSTRING:
    case CB_FINDSTRING: case CB_FINDSTRINGEXACT: case LB_FINDSTRING: case LB_FINDSTRINGEXACT:
        if (lp && IsWindowUnicode(h)) {
            wchar_t *w = dupw((const char *)lp);
            LRESULT r = SendMessageW(h, m, wp, (LPARAM)w);
            free(w);
            return r;
        }
        break;
    case WM_GETTEXT:
        if (lp && wp && IsWindowUnicode(h)) {
            wchar_t *w = (wchar_t *)malloc(sizeof(wchar_t) * (wp + 1));
            LRESULT r = SendMessageW(h, m, wp, (LPARAM)w);
            int k;
            w[r < (LRESULT)wp ? r : wp - 1] = 0;
            k = WideCharToMultiByte(CP_UTF8, 0, w, -1, (char *)lp, (int)wp, NULL, NULL);
            if (k <= 0) ((char *)lp)[0] = 0, k = 1;
            free(w);
            return k - 1;
        }
        break;
    }
    return o_SendMessageA(h, m, wp, lp);
}

/* ---- 本体の修正 ----
 * 文字列の整え（RVA 0x208ed0）は 0x7F〜0xA0 のバイトを cp1252 の記号とみなして置き換え・削除する。
 * UTF-8 の 2 バイト目以降を壊すので、その判定を外して 
 の処理だけ残す（v89.8193.37-17） */
static void patch_code(HMODULE exe)
{
    static const BYTE sig[] = {0x83, 0xF8, 0x7F, 0x7C, 0x07, 0x3D, 0xA0, 0x00, 0x00, 0x00, 0x7E, 0x0A};
    BYTE *p = (BYTE *)exe + 0x208f40;
    DWORD op;
    if (memcmp(p, sig, sizeof sig)) { tlog("sanitize: not patched (different build)"); return; }
    VirtualProtect(p, sizeof sig, PAGE_EXECUTE_READWRITE, &op);
    p[3] = 0x90; p[4] = 0x90;   /* jl を外す */
    p[10] = 0x90; p[11] = 0x90; /* jle を外す */
    VirtualProtect(p, sizeof sig, op, &op);
    FlushInstructionCache(GetCurrentProcess(), p, sizeof sig);
    tlog("sanitize patched");
}

/* ---- 組み込み ---- */
static void hook(HMODULE exe, const char *dll, const char *name, void *fn, void **orig)
{
    int n = patch_iat(exe, dll, name, fn, orig);
    if (!n) tlog("not hooked: %s!%s", dll, name);
}

/* 試験用: KERNELBASE の変換関数そのものを横取りして、IAT を通らない呼び出しも記録する */
static void install(void)
{
    HMODULE exe = GetModuleHandleW(NULL);
    wchar_t lp[MAX_PATH];
    swprintf_s(lp, MAX_PATH, L"%s\\debug.txt", g_dir);
    if (GetFileAttributesW(lp) != INVALID_FILE_ATTRIBUTES) {
        swprintf_s(lp, MAX_PATH, L"%s\\tsjp.log", g_dir);
        g_log = _wfopen(lp, L"w");
    }
    g_realACP = GetACP();
    o_MB = MultiByteToWideChar;
    o_WC = WideCharToMultiByte;
    o_GetCPInfo = GetCPInfo;
    hook(exe, "KERNEL32.DLL", "GetACP", (void *)my_GetACP, NULL);
    hook(exe, "KERNEL32.DLL", "GetCPInfo", (void *)my_GetCPInfo, NULL);
    hook(exe, "KERNEL32.DLL", "MultiByteToWideChar", (void *)my_MB, NULL);
    hook(exe, "KERNEL32.DLL", "WideCharToMultiByte", (void *)my_WC, NULL);
    hook(exe, "USER32.DLL", "CharUpperBuffA", (void *)my_CharUpperBuffA, NULL);
    hook(exe, "USER32.DLL", "CharLowerBuffA", (void *)my_CharLowerBuffA, NULL);
    hook(exe, "KERNEL32.DLL", "CreateFileA", (void *)my_CreateFileA, NULL);
    if (g_log) hook(exe, "KERNEL32.DLL", "ReadFile", (void *)my_ReadFile, NULL);
    hook(exe, "KERNEL32.DLL", "CopyFileA", (void *)my_CopyFileA, NULL);
    hook(exe, "KERNEL32.DLL", "CreateDirectoryA", (void *)my_CreateDirectoryA, NULL);
    hook(exe, "KERNEL32.DLL", "RemoveDirectoryA", (void *)my_RemoveDirectoryA, NULL);
    hook(exe, "KERNEL32.DLL", "DeleteFileA", (void *)my_DeleteFileA, NULL);
    hook(exe, "KERNEL32.DLL", "GetFileAttributesA", (void *)my_GetFileAttributesA, NULL);
    hook(exe, "KERNEL32.DLL", "SetFileAttributesA", (void *)my_SetFileAttributesA, NULL);
    hook(exe, "KERNEL32.DLL", "SetCurrentDirectoryA", (void *)my_SetCurrentDirectoryA, NULL);
    hook(exe, "KERNEL32.DLL", "GetCurrentDirectoryA", (void *)my_GetCurrentDirectoryA, NULL);
    hook(exe, "KERNEL32.DLL", "GetFullPathNameA", (void *)my_GetFullPathNameA, NULL);
    hook(exe, "KERNEL32.DLL", "GetModuleFileNameA", (void *)my_GetModuleFileNameA, NULL);
    hook(exe, "KERNEL32.DLL", "FindFirstFileA", (void *)my_FindFirstFileA, NULL);
    hook(exe, "KERNEL32.DLL", "FindNextFileA", (void *)my_FindNextFileA, NULL);
    hook(exe, "KERNEL32.DLL", "GetPrivateProfileStringA", (void *)my_GetPrivateProfileStringA, NULL);
    hook(exe, "KERNEL32.DLL", "WritePrivateProfileStringA", (void *)my_WritePrivateProfileStringA, NULL);
    hook(exe, "SHELL32.DLL", "SHGetFolderPathA", (void *)my_SHGetFolderPathA, NULL);
    hook(exe, "SHELL32.DLL", "SHCreateDirectoryExA", (void *)my_SHCreateDirectoryExA, NULL);
    hook(exe, "SHELL32.DLL", "SHGetPathFromIDListA", (void *)my_SHGetPathFromIDListA, NULL);
    hook(exe, "SHELL32.DLL", "DragQueryFileA", (void *)my_DragQueryFileA, NULL);
    hook(exe, "SHELL32.DLL", "ShellExecuteA", (void *)my_ShellExecuteA, NULL);
    o_SendMessageA = SendMessageA;
    hook(exe, "USER32.DLL", "SendMessageA", (void *)my_SendMessageA, NULL);
    hook(exe, "GDI32.DLL", "TextOutA", (void *)my_TextOutA, NULL);
    if (!patch_delay(exe, "USER32.DLL", "MessageBoxA", (void *)my_MessageBoxA)) tlog("not hooked: delay MessageBoxA");
    patch_code(exe);
    tlog("installed, real ACP %u", g_realACP);
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID res)
{
    (void)res;
    if (r == DLL_PROCESS_ATTACH) {
        wchar_t p[MAX_PATH], *q;
        DisableThreadLibraryCalls(h);
        InitializeCriticalSection(&g_cs);
        glu_init();
        GetModuleFileNameW(NULL, p, MAX_PATH);
        if (!wcsstr(_wcslwr(p), L"nwtoolset")) return TRUE;
        GetModuleFileNameW(h, g_dir, MAX_PATH);
        q = wcsrchr(g_dir, L'\\');
        if (q) *q = 0;
        wcscat_s(g_dir, MAX_PATH, L"\\nwnjp");
        if (GetFileAttributesW(g_dir) == INVALID_FILE_ATTRIBUTES) return TRUE;
        install();
    }
    return TRUE;
}

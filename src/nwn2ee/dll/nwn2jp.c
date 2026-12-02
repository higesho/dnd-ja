#define _CRT_SECURE_NO_WARNINGS
/*
 * Neverwinter Nights 2 Enhanced Edition 日本語化 version.dll
 * - nwn2.exe と同じフォルダに置く。nwn2jp フォルダがないときは素の version.dll として働く
 * - ゲームが開くファイルのうち、nwn2jp\files の下に同じ相対パスの物があればそちらを開く
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <wchar.h>

/* ---- version.dll の転送 ---- */
void *g_ver[17];
static const char *g_vernames[17] = {
    "GetFileVersionInfoA", "GetFileVersionInfoByHandle", "GetFileVersionInfoExA", "GetFileVersionInfoExW",
    "GetFileVersionInfoSizeA", "GetFileVersionInfoSizeExA", "GetFileVersionInfoSizeExW", "GetFileVersionInfoSizeW",
    "GetFileVersionInfoW", "VerFindFileA", "VerFindFileW", "VerInstallFileA", "VerInstallFileW",
    "VerLanguageNameA", "VerLanguageNameW", "VerQueryValueA", "VerQueryValueW"};

static void load_real_version(void)
{
    wchar_t p[MAX_PATH];
    HMODULE h;
    int i;
    GetSystemDirectoryW(p, MAX_PATH);
    wcscat_s(p, MAX_PATH, L"\\version.dll");
    h = LoadLibraryW(p);
    for (i = 0; i < 17; i++)
        g_ver[i] = h ? (void *)GetProcAddress(h, g_vernames[i]) : NULL;
}

/* ---- 記録 ---- */
static wchar_t g_dir[MAX_PATH];   /* nwn2jp フォルダ */
static wchar_t g_root[MAX_PATH];  /* ゲームのフォルダ（小文字、末尾に \） */
static size_t g_rootLen;
static FILE *g_log;
static CRITICAL_SECTION g_logcs;

static void jlog(const char *fmt, ...)
{
    va_list ap;
    if (!g_log) return;
    EnterCriticalSection(&g_logcs);
    va_start(ap, fmt);
    vfprintf(g_log, fmt, ap);
    va_end(ap);
    fputc('\n', g_log);
    fflush(g_log);
    LeaveCriticalSection(&g_logcs);
}

/* ---- UI の XML の直書きの英語 ----
   nwn2jp\ui.tsv: 相対パス（小文字、\ 区切り）<TAB>英語<TAB>日本語（UTF-8）
   その XML が読まれるとき、元のファイルの "英語" を "日本語" に置き換えた写しを nwn2jp\cache に作って読ませる */
#define UI_MAX 256
static struct { wchar_t rel[MAX_PATH]; char *en, *ja; } g_ui[UI_MAX];
static int g_uiN = -1;
static CRITICAL_SECTION g_uics;
static FILETIME g_uiTime;

static char *read_all(const wchar_t *p, DWORD *len)
{
    HANDLE h = CreateFileW(p, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
    DWORD n, got;
    char *b;
    if (h == INVALID_HANDLE_VALUE) return NULL;
    n = GetFileSize(h, NULL);
    b = (char *)malloc(n + 1);
    if (!b || !ReadFile(h, b, n, &got, NULL) || got != n) { CloseHandle(h); free(b); return NULL; }
    CloseHandle(h);
    b[n] = 0;
    *len = n;
    return b;
}

static void ui_load(void)
{
    wchar_t p[MAX_PATH];
    DWORD len;
    char *b, *s, *e;
    WIN32_FILE_ATTRIBUTE_DATA fa;
    g_uiN = 0;
    swprintf_s(p, MAX_PATH, L"%s\\ui.tsv", g_dir);
    if (!GetFileAttributesExW(p, GetFileExInfoStandard, &fa)) return;
    g_uiTime = fa.ftLastWriteTime;
    b = read_all(p, &len);
    if (!b) return;
    for (s = b; *s && g_uiN < UI_MAX; s = e) {
        char *t1, *t2, *nl;
        e = strchr(s, '\n');
        if (e) { nl = e; *e++ = 0; } else { nl = s + strlen(s); e = nl; }
        if (nl > s && nl[-1] == '\r') nl[-1] = 0;
        if (*s == '#' || !*s) continue;
        t1 = strchr(s, '\t');
        if (!t1) continue;
        *t1++ = 0;
        t2 = strchr(t1, '\t');
        if (!t2) continue;
        *t2++ = 0;
        MultiByteToWideChar(CP_UTF8, 0, s, -1, g_ui[g_uiN].rel, MAX_PATH);
        g_ui[g_uiN].en = t1;
        g_ui[g_uiN].ja = t2;
        g_uiN++;
    }
    /* b は表が指すので放さない */
}

/* src の中の "en" を "ja" に置き換えた新しいバッファを返す */
static char *replace_q(char *src, DWORD *len, const char *en, const char *ja)
{
    size_t le = strlen(en) + 2, lj = strlen(ja) + 2, cnt = 0, n = *len, o = 0;
    char *pe = (char *)malloc(le + 1), *pj = (char *)malloc(lj + 1), *r, *q, *d;
    sprintf_s(pe, le + 1, "\"%s\"", en);
    sprintf_s(pj, lj + 1, "\"%s\"", ja);
    for (q = strstr(src, pe); q; q = strstr(q + le, pe)) cnt++;
    if (!cnt) { free(pe); free(pj); return src; }
    d = r = (char *)malloc(n + cnt * lj + 1);
    for (q = src; ; ) {
        char *f = strstr(q, pe);
        if (!f) { memcpy(d, q, n - (q - src)); d += n - (q - src); break; }
        memcpy(d, q, f - q); d += f - q;
        memcpy(d, pj, lj); d += lj;
        q = f + le;
    }
    *d = 0;
    o = d - r;
    *len = (DWORD)o;
    free(src); free(pe); free(pj);
    return r;
}

static int ui_patch(const wchar_t *full, const wchar_t *rel, wchar_t *out)
{
    int i, hit = 0, ok = 0;
    size_t lr = wcslen(rel);
    if (lr < 4 || wcscmp(rel + lr - 4, L".xml")) return 0;
    EnterCriticalSection(&g_uics);
    if (g_uiN < 0) ui_load();
    for (i = 0; i < g_uiN; i++) if (!wcscmp(g_ui[i].rel, rel)) { hit = 1; break; }
    if (hit) {
        const wchar_t *base = wcsrchr(rel, L'\\');
        WIN32_FILE_ATTRIBUTE_DATA fa, fo;
        base = base ? base + 1 : rel;
        if (!GetFileAttributesExW(full, GetFileExInfoStandard, &fo)) fo.ftLastWriteTime = g_uiTime;
        swprintf_s(out, MAX_PATH * 2, L"%s\\cache", g_dir);
        CreateDirectoryW(out, NULL);
        swprintf_s(out, MAX_PATH * 2, L"%s\\cache\\%s", g_dir, base);
        if (GetFileAttributesExW(out, GetFileExInfoStandard, &fa) && CompareFileTime(&fa.ftLastWriteTime, &g_uiTime) > 0
            && CompareFileTime(&fa.ftLastWriteTime, &fo.ftLastWriteTime) > 0) {
            ok = 1;
        } else {
            DWORD len;
            char *b = read_all(full, &len);
            if (b) {
                HANDLE h;
                for (i = 0; i < g_uiN; i++)
                    if (!wcscmp(g_ui[i].rel, rel)) b = replace_q(b, &len, g_ui[i].en, g_ui[i].ja);
                h = CreateFileW(out, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
                if (h != INVALID_HANDLE_VALUE) {
                    DWORD w;
                    ok = WriteFile(h, b, len, &w, NULL) && w == len;
                    CloseHandle(h);
                    if (!ok) DeleteFileW(out);
                }
                free(b);
                jlog("ui patch %S %d", rel, ok);
            }
        }
    }
    LeaveCriticalSection(&g_uics);
    return ok;
}

/* ---- 冒険（.mod）の中の資源の差し替え ----
   nwn2jp\modpatch\<冒険名>\<resref>.<ext> があれば、元の .mod を cache に写し、
   その資源の中身を末尾に足して資源表の位置と大きさを書き換えたものを読ませる */
static const struct { const wchar_t *ext; WORD type; } g_rtypes[] = {
    {L"dlg", 2029}, {L"utc", 2027}, {L"uti", 2025}, {L"utm", 2051}, {L"jrl", 2056}, {L"ifo", 2014},
    {L"git", 2023}, {L"are", 2012}, {L"utp", 2044}, {L"utd", 2042}, {L"utt", 2032}, {L"utw", 2058},
    {L"uts", 2035}, {L"ute", 2040}, {L"cam", 3008}, {NULL, 0}};

static int rd_at(HANDLE h, LONGLONG off, void *buf, DWORD n)
{
    LARGE_INTEGER li;
    DWORD r;
    li.QuadPart = off;
    return SetFilePointerEx(h, li, NULL, FILE_BEGIN) && ReadFile(h, buf, n, &r, NULL) && r == n;
}

static int wr_at(HANDLE h, LONGLONG off, const void *buf, DWORD n)
{
    LARGE_INTEGER li;
    DWORD r;
    li.QuadPart = off;
    return SetFilePointerEx(h, li, NULL, off < 0 ? FILE_END : FILE_BEGIN) && WriteFile(h, buf, n, &r, NULL) && r == n;
}

static int mod_build(const wchar_t *full, const wchar_t *pdir, const wchar_t *out)
{
    wchar_t tmp[MAX_PATH * 2], pat[MAX_PATH * 2], pf[MAX_PATH * 2];
    BYTE hdr[160], *keys = NULL;
    DWORD nent, offkey, offres;
    HANDLE h, fh;
    WIN32_FIND_DATAW fd;
    int ok = 0, n = 0;
    swprintf_s(tmp, MAX_PATH * 2, L"%s.tmp", out);
    if (!CopyFileW(full, tmp, FALSE)) return 0;
    h = CreateFileW(tmp, GENERIC_READ | GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) { DeleteFileW(tmp); return 0; }
    if (!rd_at(h, 0, hdr, 160) || memcmp(hdr + 4, "V1.1", 4)) goto done;
    nent = *(DWORD *)(hdr + 16);
    offkey = *(DWORD *)(hdr + 24);
    offres = *(DWORD *)(hdr + 28);
    keys = (BYTE *)malloc((size_t)nent * 40);
    if (!keys || !rd_at(h, offkey, keys, nent * 40)) goto done;
    swprintf_s(pat, MAX_PATH * 2, L"%s\\*.*", pdir);
    fh = FindFirstFileW(pat, &fd);
    if (fh == INVALID_HANDLE_VALUE) goto done;
    ok = 1;
    do {
        wchar_t *dot;
        char rr[33];
        WORD type = 0;
        DWORD i, len;
        char *data;
        int k;
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        dot = wcsrchr(fd.cFileName, L'.');
        if (!dot || dot - fd.cFileName > 32) continue;
        for (k = 0; g_rtypes[k].ext; k++) if (!_wcsicmp(dot + 1, g_rtypes[k].ext)) type = g_rtypes[k].type;
        if (!type) continue;
        for (k = 0; fd.cFileName + k < dot; k++) rr[k] = (char)tolower(fd.cFileName[k]);
        rr[k] = 0;
        for (i = 0; i < nent; i++) {
            char kr[33];
            memcpy(kr, keys + i * 40, 32);
            kr[32] = 0;
            _strlwr(kr);
            if (!strcmp(kr, rr) && *(WORD *)(keys + i * 40 + 36) == type) break;
        }
        if (i == nent) { jlog("modpatch: %S not found", fd.cFileName); continue; }
        swprintf_s(pf, MAX_PATH * 2, L"%s\\%s", pdir, fd.cFileName);
        data = read_all(pf, &len);
        if (!data) { ok = 0; break; }
        {
            LARGE_INTEGER sz, zero;
            DWORD ent[2];
            zero.QuadPart = 0;
            if (!SetFilePointerEx(h, zero, &sz, FILE_END) || sz.QuadPart + len > 0xFFFFFFFFLL) { free(data); ok = 0; break; }
            ent[0] = (DWORD)sz.QuadPart;
            ent[1] = len;
            if (!wr_at(h, sz.QuadPart, data, len) || !wr_at(h, (LONGLONG)offres + i * 8, ent, 8)) { free(data); ok = 0; break; }
        }
        free(data);
        n++;
    } while (FindNextFileW(fh, &fd));
    FindClose(fh);
done:
    free(keys);
    CloseHandle(h);
    if (ok) ok = MoveFileExW(tmp, out, MOVEFILE_REPLACE_EXISTING);
    if (!ok) DeleteFileW(tmp);
    jlog("modpatch build %S %d (%d)", out, ok, n);
    return ok;
}

static int mod_patch(const wchar_t *full, const wchar_t *rel, wchar_t *out)
{
    wchar_t pdir[MAX_PATH * 2], name[MAX_PATH], pat[MAX_PATH * 2];
    const wchar_t *base;
    size_t lr = wcslen(rel);
    WIN32_FIND_DATAW fd;
    WIN32_FILE_ATTRIBUTE_DATA fa, fo;
    FILETIME newest;
    HANDLE fh;
    int ok = 0;
    if (lr < 5 || _wcsicmp(rel + lr - 4, L".mod")) return 0;
    base = wcsrchr(rel, L'\\');
    base = base ? base + 1 : rel;
    wcsncpy_s(name, MAX_PATH, base, wcslen(base) - 4);
    swprintf_s(pdir, MAX_PATH * 2, L"%s\\modpatch\\%s", g_dir, name);
    if (GetFileAttributesW(pdir) == INVALID_FILE_ATTRIBUTES) return 0;
    if (!GetFileAttributesExW(full, GetFileExInfoStandard, &fo)) return 0;
    newest = fo.ftLastWriteTime;
    swprintf_s(pat, MAX_PATH * 2, L"%s\\*.*", pdir);
    fh = FindFirstFileW(pat, &fd);
    if (fh != INVALID_HANDLE_VALUE) {
        do {
            if (CompareFileTime(&fd.ftLastWriteTime, &newest) > 0) newest = fd.ftLastWriteTime;
        } while (FindNextFileW(fh, &fd));
        FindClose(fh);
    }
    EnterCriticalSection(&g_uics);
    swprintf_s(out, MAX_PATH * 2, L"%s\\cache", g_dir);
    CreateDirectoryW(out, NULL);
    swprintf_s(out, MAX_PATH * 2, L"%s\\cache\\%s", g_dir, base);
    if (GetFileAttributesExW(out, GetFileExInfoStandard, &fa) && CompareFileTime(&fa.ftLastWriteTime, &newest) > 0
        && fa.nFileSizeLow >= fo.nFileSizeLow)
        ok = 1;
    else
        ok = mod_build(full, pdir, out);
    LeaveCriticalSection(&g_uics);
    return ok;
}

/* ---- ファイルの読み替え ---- */
/* f をゲームのフォルダからの相対パスにし、nwn2jp\files に同じ物があれば out に入れて 1 を返す */
static void vm_lazy(void);

static int overlay_of(const wchar_t *f, wchar_t *out)
{
    wchar_t full[MAX_PATH * 2], low[MAX_PATH * 2];
    DWORD n;
    size_t i, k;
    vm_lazy();
    if (!f || !*f) return 0;
    n = GetFullPathNameW(f, MAX_PATH * 2, full, NULL);
    if (!n || n >= MAX_PATH * 2) return 0;
    /* 小文字にし、区切りの / と重なりをまとめる */
    for (i = 0, k = 0; full[i]; i++) {
        wchar_t c = full[i] == L'/' ? L'\\' : towlower(full[i]);
        if (c == L'\\' && k && low[k - 1] == L'\\') continue;
        low[k++] = c;
    }
    low[k] = 0;
    if (k <= g_rootLen || wcsncmp(low, g_root, g_rootLen)) return 0;
    swprintf_s(out, MAX_PATH * 2, L"%s\\files\\%s", g_dir, low + g_rootLen);
    if (GetFileAttributesW(out) != INVALID_FILE_ATTRIBUTES) return 1;
    /* 画面のフォント（ui\default\fonts\*.ttf）は日本語のフォントに。名前に太字の印があれば Bold */
    if (!wcsncmp(low + g_rootLen, L"ui\\default\\fonts\\", 17) && k > 4 && !wcscmp(low + k - 4, L".ttf")) {
        const wchar_t *b = low + g_rootLen + 17;
        int bold = wcsstr(b, L"bold") || !wcsncmp(b, L"nwn2_mainb", 10) || !wcsncmp(b, L"nwn2_titleb", 11);
        swprintf_s(out, MAX_PATH * 2, L"%s\\fonts\\%s", g_dir, bold ? L"BIZUDPGothic-Bold.ttf" : L"BIZUDPGothic-Regular.ttf");
        if (GetFileAttributesW(out) != INVALID_FILE_ATTRIBUTES) return 1;
    }
    if (mod_patch(low, low + g_rootLen, out)) return 1;
    return ui_patch(low, low + g_rootLen, out);
}

#ifdef NWN2JP_TEST
static void log_open(const char *how, const wchar_t *f)
{
    if (f && *f && !wcsstr(f, L"\\\\?\\")) jlog("open %s %S", how, f);
}
#else
#define log_open(a, b)
#endif

typedef HANDLE(WINAPI *fnCFW)(LPCWSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
typedef HANDLE(WINAPI *fnCFA)(LPCSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
typedef HANDLE(WINAPI *fnCF2)(LPCWSTR, DWORD, DWORD, DWORD, LPCREATEFILE2_EXTENDED_PARAMETERS);
typedef FILE *(__cdecl *fnFopen)(const char *, const char *);
typedef errno_t(__cdecl *fnFopenS)(FILE **, const char *, const char *);
typedef FILE *(__cdecl *fnWfopen)(const wchar_t *, const wchar_t *);
static fnCFW o_CFW;
static fnCFA o_CFA;
static fnCF2 o_CF2;
static fnFopen o_fopen;
static fnFopenS o_fopen_s;
static fnWfopen o_wfopen;

static int utf8_highvalid_n(const unsigned char *s, int n);

static int to_w(const char *a, wchar_t *w)
{
    UINT cp = CP_ACP;
    if (a && utf8_highvalid_n((const unsigned char *)a, -1)) cp = CP_UTF8; /* ゲームは日本語の名前を UTF-8 で持つ */
    return a && MultiByteToWideChar(cp, 0, a, -1, w, MAX_PATH * 2) > 0;
}

static int is_read_mode(const wchar_t *m)
{
    return m && !wcschr(m, L'w') && !wcschr(m, L'a') && !wcschr(m, L'+');
}

static HANDLE WINAPI my_CFW(LPCWSTR f, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD d, DWORD fl, HANDLE t)
{
    wchar_t o[MAX_PATH * 2];
    log_open("W", f);
    if (!(a & GENERIC_WRITE) && overlay_of(f, o)) return o_CFW(o, a, s, sa, d, fl, t);
    return o_CFW(f, a, s, sa, d, fl, t);
}

static HANDLE WINAPI my_CFA(LPCSTR f, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD d, DWORD fl, HANDLE t)
{
    wchar_t w[MAX_PATH * 2], o[MAX_PATH * 2];
    if (to_w(f, w)) {
        log_open("A", w);
        if (!(a & GENERIC_WRITE) && overlay_of(w, o)) return o_CFW(o, a, s, sa, d, fl, t);
    }
    return o_CFA(f, a, s, sa, d, fl, t);
}

static HANDLE WINAPI my_CF2(LPCWSTR f, DWORD a, DWORD s, DWORD d, LPCREATEFILE2_EXTENDED_PARAMETERS p)
{
    wchar_t o[MAX_PATH * 2];
    log_open("2", f);
    if (!(a & GENERIC_WRITE) && overlay_of(f, o)) return o_CF2(o, a, s, d, p);
    return o_CF2(f, a, s, d, p);
}

static FILE *__cdecl my_fopen(const char *f, const char *m)
{
    wchar_t w[MAX_PATH * 2], wm[16], o[MAX_PATH * 2];
    if (to_w(f, w) && m && MultiByteToWideChar(CP_ACP, 0, m, -1, wm, 16)) {
        log_open("fopen", w);
        if (is_read_mode(wm) && overlay_of(w, o)) return o_wfopen ? o_wfopen(o, wm) : _wfopen(o, wm);
    }
    return o_fopen(f, m);
}

static errno_t __cdecl my_fopen_s(FILE **pf, const char *f, const char *m)
{
    wchar_t w[MAX_PATH * 2], wm[16], o[MAX_PATH * 2];
    if (to_w(f, w) && m && MultiByteToWideChar(CP_ACP, 0, m, -1, wm, 16)) {
        log_open("fopen_s", w);
        if (is_read_mode(wm) && overlay_of(w, o)) return _wfopen_s(pf, o, wm);
    }
    return o_fopen_s(pf, f, m);
}

static FILE *__cdecl my_wfopen(const wchar_t *f, const wchar_t *m)
{
    wchar_t o[MAX_PATH * 2];
    log_open("wfopen", f);
    if (is_read_mode(m) && overlay_of(f, o)) return o_wfopen(o, m);
    return o_wfopen(f, m);
}

/* ---- 取り込み表の書き換え ---- */
static int patch_iat(HMODULE mod, const char *dll, const char *fn, void *repl, void **orig)
{
    BYTE *b = (BYTE *)mod;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    IMAGE_IMPORT_DESCRIPTOR *imp = (IMAGE_IMPORT_DESCRIPTOR *)(b + dd->VirtualAddress);
    for (; imp->Name; imp++) {
        IMAGE_THUNK_DATA *th, *oth;
        if (_stricmp((char *)(b + imp->Name), dll)) continue;
        th = (IMAGE_THUNK_DATA *)(b + imp->FirstThunk);
        oth = (IMAGE_THUNK_DATA *)(b + imp->OriginalFirstThunk);
        for (; oth->u1.AddressOfData; th++, oth++) {
            IMAGE_IMPORT_BY_NAME *ibn;
            DWORD op;
            if (IMAGE_SNAP_BY_ORDINAL(oth->u1.Ordinal)) continue;
            ibn = (IMAGE_IMPORT_BY_NAME *)(b + oth->u1.AddressOfData);
            if (strcmp((char *)ibn->Name, fn)) continue;
            VirtualProtect(&th->u1.Function, 8, PAGE_READWRITE, &op);
            *orig = (void *)th->u1.Function;
            th->u1.Function = (ULONG_PTR)repl;
            VirtualProtect(&th->u1.Function, 8, op, &op);
            return 1;
        }
    }
    return 0;
}

#ifdef NWN2JP_TEST
/* ---- 試験用の操作（nwn2jp\cmd.txt の命令を実行する。本物のマウスは動かさない） ---- */
typedef BOOL(WINAPI *fnGetCursorPos)(LPPOINT);
typedef SHORT(WINAPI *fnKeyState)(int);
typedef BOOL(WINAPI *fnSetCursorPos)(int, int);
typedef BOOL(WINAPI *fnClipCursor)(const RECT *);
typedef HWND(WINAPI *fnGetWnd)(void);
static fnGetCursorPos o_GetCursorPos;
static fnKeyState o_GetAsyncKeyState, o_GetKeyState;
static fnSetCursorPos o_SetCursorPos;
static fnClipCursor o_ClipCursor;
static fnGetWnd o_GetForegroundWindow, o_GetActiveWindow, o_GetFocus;
static volatile int g_fake;        /* 1 なら偽のカーソル位置を返す */
static volatile POINT g_fakePt;    /* 画面座標 */
static volatile unsigned char g_fakeKey[256];
static HWND g_hwnd;

static BOOL WINAPI my_GetCursorPos(LPPOINT p)
{
    if (g_fake && p) {
        p->x = g_fakePt.x;
        p->y = g_fakePt.y;
        return TRUE;
    }
    return o_GetCursorPos(p);
}
static SHORT WINAPI my_GetAsyncKeyState(int vk)
{
    if (g_fake && vk >= 0 && vk < 256 && g_fakeKey[vk]) return (SHORT)0x8001;
    return g_fake ? 0 : o_GetAsyncKeyState(vk);
}
static SHORT WINAPI my_GetKeyState(int vk)
{
    if (g_fake && vk >= 0 && vk < 256 && g_fakeKey[vk]) return (SHORT)0x8000;
    return g_fake ? 0 : o_GetKeyState(vk);
}
typedef BOOL(WINAPI *fnGetKeyboardState)(PBYTE);
static fnGetKeyboardState o_GetKeyboardState;
static BOOL WINAPI my_GetKeyboardState(PBYTE k)
{
    BOOL r = o_GetKeyboardState(k);
    int i;
    if (g_fake && k) {
        for (i = 0; i < 256; i++) k[i] = g_fakeKey[i] ? 0x80 : 0;
    }
    return r;
}
static BOOL WINAPI my_SetCursorPos(int x, int y)
{
    if (g_fake) {
        g_fakePt.x = x;
        g_fakePt.y = y;
        return TRUE;
    }
    return o_SetCursorPos(x, y);
}
static BOOL WINAPI my_ClipCursor(const RECT *r)
{
    if (g_fake) return TRUE;
    return o_ClipCursor(r);
}
/* 生の入力（WM_INPUT）の偽物: lParam に FAKE_RI + 番号を入れて送り、GetRawInputData で中身を返す */
typedef UINT(WINAPI *fnGetRawInputData)(HRAWINPUT, UINT, LPVOID, PUINT, UINT);
static fnGetRawInputData o_GetRawInputData;
#define FAKE_RI 0x7AFE0000u
#define FAKE_RN 64
static RAWINPUT g_ri[FAKE_RN];
static volatile LONG g_riN;
static UINT WINAPI my_GetRawInputData(HRAWINPUT h, UINT cmd, LPVOID data, PUINT size, UINT hs)
{
    ULONG_PTR v = (ULONG_PTR)h;
    if ((v & 0xFFFF0000u) == FAKE_RI && (v & 0xFFFF) < FAKE_RN) {
        RAWINPUT *r = &g_ri[v & 0xFFFF];
        UINT need = cmd == RID_HEADER ? sizeof(RAWINPUTHEADER) : r->header.dwSize;
        if (!data) { *size = need; return 0; }
        if (*size < need) { *size = need; return (UINT)-1; }
        memcpy(data, r, need);
        return need;
    }
    return o_GetRawInputData(h, cmd, data, size, hs);
}
static void post_ri(RAWINPUT *r)
{
    LONG i = InterlockedIncrement(&g_riN) % FAKE_RN;
    g_ri[i] = *r;
    PostMessageW(g_hwnd, WM_INPUT, RIM_INPUT, (LPARAM)(FAKE_RI | (ULONG_PTR)i));
}
static void ri_mouse(USHORT btn)
{
    RAWINPUT r;
    memset(&r, 0, sizeof r);
    r.header.dwType = RIM_TYPEMOUSE;
    r.header.dwSize = sizeof(RAWINPUTHEADER) + sizeof(RAWMOUSE);
    r.data.mouse.usFlags = MOUSE_MOVE_RELATIVE;
    r.data.mouse.usButtonFlags = btn;
    post_ri(&r);
}
static void ri_key(int vk, int up)
{
    RAWINPUT r;
    memset(&r, 0, sizeof r);
    r.header.dwType = RIM_TYPEKEYBOARD;
    r.header.dwSize = sizeof(RAWINPUTHEADER) + sizeof(RAWKEYBOARD);
    r.data.keyboard.MakeCode = (USHORT)MapVirtualKeyW(vk, 0);
    r.data.keyboard.Flags = up ? RI_KEY_BREAK : RI_KEY_MAKE;
    r.data.keyboard.VKey = (USHORT)vk;
    r.data.keyboard.Message = up ? WM_KEYUP : WM_KEYDOWN;
    post_ri(&r);
}

static HWND WINAPI my_GetForegroundWindow(void) { return g_fake && g_hwnd ? g_hwnd : o_GetForegroundWindow(); }
static HWND WINAPI my_GetActiveWindow(void) { return g_fake && g_hwnd ? g_hwnd : o_GetActiveWindow(); }
static HWND WINAPI my_GetFocus(void) { return g_fake && g_hwnd ? g_hwnd : o_GetFocus(); }

static BOOL CALLBACK find_wnd(HWND h, LPARAM l)
{
    DWORD pid;
    RECT r;
    GetWindowThreadProcessId(h, &pid);
    if (pid == GetCurrentProcessId() && IsWindowVisible(h) && GetClientRect(h, &r) && r.right > 200) {
        *(HWND *)l = h;
        return FALSE;
    }
    return TRUE;
}

static void fake_move(int x, int y)
{
    POINT p = {x, y};
    ClientToScreen(g_hwnd, &p);
    g_fakePt.x = p.x;
    g_fakePt.y = p.y;
    g_fake = 1;
    PostMessageW(g_hwnd, WM_MOUSEMOVE, 0, MAKELPARAM(x, y));
}

static DWORD WINAPI test_thread(LPVOID unused)
{
    wchar_t cf[MAX_PATH];
    (void)unused;
    swprintf_s(cf, MAX_PATH, L"%s\\cmd.txt", g_dir);
    for (;;) {
        FILE *f;
        char line[512];
        Sleep(100);
        f = _wfopen(cf, L"r");
        if (!f) continue;
        if (!g_hwnd) EnumWindows(find_wnd, (LPARAM)&g_hwnd);
        while (fgets(line, sizeof line, f)) {
            int x, y, a;
            if (!g_hwnd) break;
            if (sscanf(line, "click %d %d", &x, &y) == 2 || sscanf(line, "rclick %d %d", &x, &y) == 2) {
                int r = line[0] == 'r';
                int vk = r ? VK_RBUTTON : VK_LBUTTON;
                fake_move(x, y);
                Sleep(150);
                g_fakeKey[vk] = 1;
                ri_mouse(r ? RI_MOUSE_RIGHT_BUTTON_DOWN : RI_MOUSE_LEFT_BUTTON_DOWN);
                PostMessageW(g_hwnd, r ? WM_RBUTTONDOWN : WM_LBUTTONDOWN, r ? MK_RBUTTON : MK_LBUTTON, MAKELPARAM(x, y));
                Sleep(100);
                g_fakeKey[vk] = 0;
                ri_mouse(r ? RI_MOUSE_RIGHT_BUTTON_UP : RI_MOUSE_LEFT_BUTTON_UP);
                PostMessageW(g_hwnd, r ? WM_RBUTTONUP : WM_LBUTTONUP, 0, MAKELPARAM(x, y));
            } else if (sscanf(line, "move %d %d", &x, &y) == 2) {
                fake_move(x, y);
            } else if (sscanf(line, "key %d", &a) == 1) {
                g_fake = 1;
                g_fakeKey[a & 255] = 1;
                ri_key(a, 0);
                PostMessageW(g_hwnd, WM_KEYDOWN, a, 1 | (MapVirtualKeyW(a, 0) << 16));
                Sleep(100);
                g_fakeKey[a & 255] = 0;
                ri_key(a, 1);
                PostMessageW(g_hwnd, WM_KEYUP, a, 0xC0000001 | (MapVirtualKeyW(a, 0) << 16));
            } else if (sscanf(line, "hold %d %d", &a, &x) == 2) {
                g_fake = 1;
                g_fakeKey[a & 255] = 1;
                ri_key(a, 0);
                PostMessageW(g_hwnd, WM_KEYDOWN, a, 1 | (MapVirtualKeyW(a, 0) << 16));
                Sleep(x);
                g_fakeKey[a & 255] = 0;
                ri_key(a, 1);
                PostMessageW(g_hwnd, WM_KEYUP, a, 0xC0000001 | (MapVirtualKeyW(a, 0) << 16));
            } else if (sscanf(line, "wheel %d", &a) == 1) {
                RAWINPUT r;
                POINT p;
                memset(&r, 0, sizeof r);
                r.header.dwType = RIM_TYPEMOUSE;
                r.header.dwSize = sizeof(RAWINPUTHEADER) + sizeof(RAWMOUSE);
                r.data.mouse.usButtonFlags = RI_MOUSE_WHEEL;
                r.data.mouse.usButtonData = (USHORT)(short)(a * WHEEL_DELTA);
                post_ri(&r);
                p.x = g_fakePt.x; p.y = g_fakePt.y;
                PostMessageW(g_hwnd, WM_MOUSEWHEEL, MAKEWPARAM(0, a * WHEEL_DELTA), MAKELPARAM(p.x, p.y));
            } else if (sscanf(line, "kdown %d", &a) == 1) {
                g_fake = 1;
                g_fakeKey[a & 255] = 1;
                ri_key(a, 0);
                PostMessageW(g_hwnd, WM_KEYDOWN, a, 1 | (MapVirtualKeyW(a, 0) << 16));
            } else if (sscanf(line, "kup %d", &a) == 1) {
                g_fakeKey[a & 255] = 0;
                ri_key(a, 1);
                PostMessageW(g_hwnd, WM_KEYUP, a, 0xC0000001 | (MapVirtualKeyW(a, 0) << 16));
            } else if (sscanf(line, "char %d", &a) == 1) {
                PostMessageW(g_hwnd, WM_CHAR, a, 1);
            } else if (sscanf(line, "wait %d", &a) == 1) {
                Sleep(a);
            } else if (!strncmp(line, "release", 7)) {
                g_fake = 0;
            }
            Sleep(120);
        }
        fclose(f);
        _wremove(cf);
    }
}

static void start_test(HMODULE exe)
{
    const char *u = "USER32.dll";
    patch_iat(exe, u, "GetCursorPos", (void *)my_GetCursorPos, (void **)&o_GetCursorPos);
    patch_iat(exe, u, "GetAsyncKeyState", (void *)my_GetAsyncKeyState, (void **)&o_GetAsyncKeyState);
    patch_iat(exe, u, "GetKeyState", (void *)my_GetKeyState, (void **)&o_GetKeyState);
    patch_iat(exe, u, "SetCursorPos", (void *)my_SetCursorPos, (void **)&o_SetCursorPos);
    patch_iat(exe, u, "ClipCursor", (void *)my_ClipCursor, (void **)&o_ClipCursor);
    patch_iat(exe, u, "GetForegroundWindow", (void *)my_GetForegroundWindow, (void **)&o_GetForegroundWindow);
    patch_iat(exe, u, "GetActiveWindow", (void *)my_GetActiveWindow, (void **)&o_GetActiveWindow);
    patch_iat(exe, u, "GetFocus", (void *)my_GetFocus, (void **)&o_GetFocus);
    patch_iat(exe, u, "GetRawInputData", (void *)my_GetRawInputData, (void **)&o_GetRawInputData);
    patch_iat(exe, u, "GetKeyboardState", (void *)my_GetKeyboardState, (void **)&o_GetKeyboardState);
    CreateThread(NULL, 0, test_thread, NULL, 0, NULL);
}
#endif

/* どの DLL から取り込んでいても、名前が fn の取り込みを全部書き換える（最初に見つけた本物を orig に） */
static int patch_iat_any(HMODULE mod, const char *fn, void *repl, void **orig)
{
    BYTE *b = (BYTE *)mod;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    IMAGE_IMPORT_DESCRIPTOR *imp;
    int n = 0;
    if (!dd->VirtualAddress) return 0;
    for (imp = (IMAGE_IMPORT_DESCRIPTOR *)(b + dd->VirtualAddress); imp->Name; imp++) {
        IMAGE_THUNK_DATA *th, *oth;
        if (!imp->OriginalFirstThunk) continue;
        th = (IMAGE_THUNK_DATA *)(b + imp->FirstThunk);
        oth = (IMAGE_THUNK_DATA *)(b + imp->OriginalFirstThunk);
        for (; oth->u1.AddressOfData; th++, oth++) {
            IMAGE_IMPORT_BY_NAME *ibn;
            DWORD op;
            if (IMAGE_SNAP_BY_ORDINAL(oth->u1.Ordinal)) continue;
            ibn = (IMAGE_IMPORT_BY_NAME *)(b + oth->u1.AddressOfData);
            if (strcmp((char *)ibn->Name, fn)) continue;
            if ((void *)th->u1.Function == repl) continue;
            VirtualProtect(&th->u1.Function, 8, PAGE_READWRITE, &op);
            if (!*orig) *orig = (void *)th->u1.Function;
            th->u1.Function = (ULONG_PTR)repl;
            VirtualProtect(&th->u1.Function, 8, op, &op);
            n++;
        }
    }
    return n;
}

static HMODULE g_self;

/* ---- UTF-8 の名前 ----
   ゲームは日本語のモジュール名などを UTF-8 の文字列で持ち、標準ライブラリ（std::filesystem など）が
   それを ANSI（cp932）として広い文字に直そうとして失敗し、例外で落ちる（日本語の名前のモジュール）。
   ANSI として直すよう頼まれた文字列が UTF-8 として正しく、8 ビットの字を含むときは UTF-8 で直す */
typedef int (WINAPI *fnMB)(UINT, DWORD, LPCCH, int, LPWSTR, int);
static fnMB o_MB;
static UINT g_acp;

static int utf8_highvalid_n(const unsigned char *s, int n)
{
    int high = 0, i = 0, k;
    if (n < 0) n = (int)strlen((const char *)s);
    while (i < n) {
        unsigned c = s[i];
        if (c < 0x80) { i++; continue; }
        high = 1;
        if (c >= 0xC2 && c <= 0xDF) k = 1;
        else if (c >= 0xE0 && c <= 0xEF) k = 2;
        else if (c >= 0xF0 && c <= 0xF4) k = 3;
        else return 0;
        for (i++; k--; i++) if (i >= n || (s[i] & 0xC0) != 0x80) return 0;
    }
    return high;
}

static int WINAPI my_MB(UINT cp, DWORD fl, LPCCH s, int n, LPWSTR w, int wn)
{
    if (s && (cp == CP_ACP || cp == CP_THREAD_ACP || cp == g_acp) && utf8_highvalid_n((const unsigned char *)s, n)) {
        cp = CP_UTF8;
        fl &= MB_ERR_INVALID_CHARS;
    }
    return o_MB(cp, fl, s, n, w, wn);
}

/* 読み込まれている全モジュール（自分以外）の取り込みを書き換える */
static void patch_all_modules(void)
{
    static const char *crtdlls[] = {"ucrtbase.dll", "msvcp140.dll", "nwn2_memorymgr64.dll", NULL};
    HMODULE m;
    int i, n = 0;
    for (i = 0; crtdlls[i]; i++) {
        m = GetModuleHandleA(crtdlls[i]);
        if (!m || m == g_self) continue;
        n += patch_iat_any(m, "CreateFileW", (void *)my_CFW, (void **)&o_CFW);
        n += patch_iat_any(m, "CreateFileA", (void *)my_CFA, (void **)&o_CFA);
        n += patch_iat_any(m, "CreateFile2", (void *)my_CF2, (void **)&o_CF2);
        n += patch_iat_any(m, "MultiByteToWideChar", (void *)my_MB, (void **)&o_MB);
        jlog("module %s patched %d", crtdlls[i], n);
    }
}

/* ---- 台本の文 ----
   台本（.ncs）の文字列は英語のまま。画面に出す命令（SpeakString・SendMessageToPC など）が呼ばれる直前に、
   VM の積み荷の上にある引数の文を ncs.tsv の訳に置き換える。命令の呼び出しは CNWVirtualMachineCommands の
   仮想関数 RunCommand(id, 引数の数) を通るので、その仮想関数表の欄を差し替える。
   nwn2.exe の版が違えば（下の確かめが合わなければ）何もしない */
#define RVA_CMD_VTBL_INIT 0x1a45fa8   /* 表の InitializeCommands の欄 */
#define RVA_CMD_VTBL_RUN  0x1a45fb0   /* 表の RunCommand の欄 */
#define RVA_INITCMDS      0xca2780
#define RVA_RUNCMD        0xca7100
#define RVA_VM_GLOBAL     0x1db1c28   /* CVirtualMachine * */
#define RVA_EXOSTR_DTOR   0x37eef0
#define VM_STK_COUNT 0x240
#define VM_STK_TYPES 0x250
#define VM_STK_VALS  0x258
#define VM_T_STRING  5

typedef struct { char *s; unsigned len; } ExoStr;
typedef int (*fnRunCmd)(void *self, int id, int argc);
typedef void (*fnExoDtor)(ExoStr *s);
typedef void *(*fnNewArr)(size_t n, const char *file, int line);
static fnRunCmd o_RunCmd;
static fnExoDtor p_ExoDtor;
static fnNewArr p_NewArr;
static BYTE *g_exe;

/* 命令の番号と、訳す引数の位置（ビット） */
static const struct { int id; unsigned args; } g_dispCmds[] = {
    {39, 1u << 0},     /* ActionSpeakString */
    {221, 1u << 0},    /* SpeakString */
    {284, 1u << 1},    /* SetCustomToken */
    {374, 1u << 1},    /* SendMessageToPC */
    {526, 1u << 0},    /* FloatingTextStringOnCreature */
    {554, 1u << 4},    /* PopUpDeathGUIPanel */
    {563, 1u << 0},    /* SendMessageToAllDMs */
    {860, (1u << 2) | (1u << 8) | (1u << 10)},  /* DisplayMessageBox */
    {888, 1u << 4},    /* SetGUIObjectText */
    {897, 1u << 1},    /* SetFirstName */
    {898, 1u << 1},    /* SetLastName */
    {899, 1u << 1},    /* SetDescription */
    {906, (1u << 2) | (1u << 8) | (1u << 10)},  /* DisplayInputBox */
    {945, 1u << 1},    /* SetKeyRequiredFeedbackMessage */
    {979, 1u << 1},    /* SetNoticeText */
    {1032, 1u << 3},   /* SendChatMessage */
};
#define NCMD 0x422
static unsigned g_cmdArgs[NCMD];

typedef struct { char **key, **val; unsigned cap; unsigned short lens[512]; int nlens; } StrMap;
static StrMap g_ncs;

/* 型: 鍵に {} を含む行（例 "{} paralyzes {}!" → "{1}は{2}を麻痺させた！"）。名前などを挟んでつないだ文を語順ごと置き換える */
#define NTMPL 256
static struct { const char *key, *val; } g_tmpl[NTMPL];
static int g_ntmpl;

static unsigned fnv_n(const char *s, size_t n)
{
    unsigned h = 2166136261u;
    while (n--) h = (h ^ (unsigned char)*s++) * 16777619u;
    return h;
}

static void map_load(StrMap *m, const wchar_t *name)
{
    wchar_t fp[MAX_PATH];
    DWORD sz, n = 0;
    char *d, *s, *e;
    swprintf_s(fp, MAX_PATH, L"%s\\%s", g_dir, name);
    d = read_all(fp, &sz);
    if (!d) return;
    for (s = d; *s; s++)
        if (*s == '\n') n++;
    m->cap = 1;
    while (m->cap < n * 3 + 16) m->cap <<= 1;
    m->key = (char **)calloc(m->cap, sizeof(char *));
    m->val = (char **)calloc(m->cap, sizeof(char *));
    for (s = d; *s; s = e) {
        char *t, *nl;
        unsigned h, L;
        int j, have = 0;
        e = strchr(s, '\n');
        if (e) { nl = e; *e++ = 0; } else { nl = s + strlen(s); e = nl; }
        if (nl > s && nl[-1] == '\r') nl[-1] = 0;
        if (*s == '#' || !*s) continue;
        t = strchr(s, '\t');
        if (!t) continue;
        *t++ = 0;
        if (m == &g_ncs && strstr(s, "{}")) {
            if (g_ntmpl < NTMPL) { g_tmpl[g_ntmpl].key = s; g_tmpl[g_ntmpl].val = t; g_ntmpl++; }
            continue;
        }
        L = (unsigned)strlen(s);
        h = fnv_n(s, L) & (m->cap - 1);
        while (m->key[h] && strcmp(m->key[h], s)) h = (h + 1) & (m->cap - 1);
        m->key[h] = s;
        m->val[h] = t;
        for (j = 0; j < m->nlens; j++)
            if (m->lens[j] == L) have = 1;
        if (!have && m->nlens < 512 && L < 65536) m->lens[m->nlens++] = (unsigned short)L;
    }
    /* d は表が指すので放さない */
}

static const char *map_get(StrMap *m, const char *s, size_t n)
{
    unsigned h;
    if (!m->cap) return NULL;
    h = fnv_n(s, n) & (m->cap - 1);
    while (m->key[h]) {
        if (strlen(m->key[h]) == n && !memcmp(m->key[h], s, n)) return m->val[h];
        h = (h + 1) & (m->cap - 1);
    }
    return NULL;
}

/* 型 k（{} で区切った定数の並び）に s が合えば、訳 v の {1}{2}…（または順に {}）に挟まれた部分を入れて返す。結果は malloc */
static char *tmpl_try(const char *s, const char *k, const char *v)
{
    const char *cap[8];
    size_t capl[8], n = strlen(s), pos = 0, outn;
    int nc = 0, seq = 0;
    const char *p = k;
    char *o, *q;
    for (;;) {
        const char *br = strstr(p, "{}");
        size_t sl = br ? (size_t)(br - p) : strlen(p);
        if (p == k) {                       /* 最初の定数は頭に合う */
            if (sl > n || memcmp(s, p, sl)) return NULL;
            pos = sl;
        } else if (!br) {                   /* 最後の定数は尻に合う */
            if (sl > n - pos || memcmp(s + n - sl, p, sl)) return NULL;
            if (n - sl <= (size_t)(cap[nc - 1] - s)) return NULL;
            capl[nc - 1] = n - sl - (cap[nc - 1] - s);
            pos = n;
        } else {                            /* 途中の定数は前から探す（挟む部分は 1 字以上） */
            const char *f;
            char seg[256];
            if (sl == 0 || sl >= sizeof seg) return NULL;
            memcpy(seg, p, sl);
            seg[sl] = 0;
            f = pos + 1 <= n ? strstr(s + pos + 1, seg) : NULL;
            if (!f) return NULL;
            capl[nc - 1] = (size_t)(f - cap[nc - 1]);
            pos = (size_t)(f - s) + sl;
        }
        if (!br) break;
        if (nc >= 8 || pos >= n) return NULL;
        cap[nc] = s + pos;
        capl[nc] = 0;
        nc++;
        p = br + 2;
        if (!*p) {                          /* 型が {} で終わる: 残り全部 */
            capl[nc - 1] = n - pos;
            break;
        }
    }
    outn = strlen(v) + n + 1;
    o = (char *)malloc(outn);
    if (!o) return NULL;
    q = o;
    for (p = v; *p;) {
        int idx = -1;
        if (p[0] == '{' && p[1] == '}') { idx = seq++; p += 2; }
        else if (p[0] == '{' && p[1] >= '1' && p[1] <= '8' && p[2] == '}') { idx = p[1] - '1'; p += 3; }
        if (idx >= 0) {
            if (idx < nc) { memcpy(q, cap[idx], capl[idx]); q += capl[idx]; }
            continue;
        }
        *q++ = *p++;
    }
    *q = 0;
    return o;
}

/* 丸ごと一致、型、なければ先頭（鍵が空白か : で終わる）・末尾（鍵が空白で始まる）の一致。結果は malloc */
static char *ncs_tr(const char *s)
{
    size_t n = strlen(s), pl = 0, sl = 0, a, b, mid;
    const char *j, *pj = NULL, *sj = NULL;
    char *o;
    int k;
    if (n < 2) return NULL;
    j = map_get(&g_ncs, s, n);
    if (j) return _strdup(j);
    for (k = 0; k < g_ntmpl; k++) {
        o = tmpl_try(s, g_tmpl[k].key, g_tmpl[k].val);
        if (o) return o;
    }
    for (k = 0; k < g_ncs.nlens; k++) {
        size_t L = g_ncs.lens[k];
        const char *v;
        if (L >= n || L < 3) continue;
        if (L > pl && (s[L - 1] == ' ' || s[L - 1] == ':') && (v = map_get(&g_ncs, s, L))) { pj = v; pl = L; }
        if (L > sl && s[n - L] == ' ' && (v = map_get(&g_ncs, s + n - L, L))) { sj = v; sl = L; }
    }
    if (pl + sl > n) sl = 0, sj = NULL;
    if (!pj && !sj) return NULL;
    a = pj ? strlen(pj) : 0;
    b = sj ? strlen(sj) : 0;
    mid = n - pl - sl;
    o = (char *)malloc(a + mid + b + 1);
    memcpy(o, pj ? pj : "", a);
    memcpy(o + a, s + pl, mid);
    memcpy(o + a + mid, sj ? sj : "", b);
    o[a + mid + b] = 0;
    return o;
}

static int my_RunCmd(void *self, int id, int argc)
{
    if (id >= 0 && id < NCMD && g_cmdArgs[id]) {
        BYTE *vm = *(BYTE **)(g_exe + RVA_VM_GLOBAL);
        if (vm) {
            int cnt = *(int *)(vm + VM_STK_COUNT), pos;
            BYTE *types = *(BYTE **)(vm + VM_STK_TYPES);
            void **vals = *(void ***)(vm + VM_STK_VALS);
            for (pos = 0; pos < argc && pos < 16; pos++) {
                int slot = cnt - 1 - pos;
                ExoStr *es;
                char *t;
                size_t n;
                if (!(g_cmdArgs[id] & (1u << pos))) continue;
                if (slot < 0 || !types || !vals || types[slot] != VM_T_STRING) continue;
                es = (ExoStr *)vals[slot];
                if (!es || !es->s || !*es->s) continue;
                t = ncs_tr(es->s);
                if (!t) continue;
                n = strlen(t);
                {
                    char *nb = (char *)p_NewArr(n + 1, "nwn2jp", 0);
                    if (nb) {
                        memcpy(nb, t, n + 1);
                        jlog("ncs %d.%d [%s]", id, pos, es->s);
                        p_ExoDtor(es);
                        es->s = nb;
                        es->len = (unsigned)(n + 1);
                    }
                }
                free(t);
            }
        }
    }
    return o_RunCmd(self, id, argc);
}

static void vm_install(HMODULE exe)
{
    static const BYTE runSig[] = {0x48, 0x83, 0xEC, 0x28, 0x81, 0xFA, 0x22, 0x04, 0x00, 0x00};
    static const BYTE dtorSig[] = {0x48, 0x89, 0x5C, 0x24, 0x08, 0x57, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x8B, 0xD9, 0x48, 0x8B, 0x39};
    BYTE *b = (BYTE *)exe;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    ULONG_PTR *slot;
    HMODULE mm;
    DWORD op;
    size_t i;
    if (nt->OptionalHeader.SizeOfImage < RVA_VM_GLOBAL + 8) return;
    slot = (ULONG_PTR *)(b + RVA_CMD_VTBL_RUN);
    if (*(ULONG_PTR *)(b + RVA_CMD_VTBL_INIT) != (ULONG_PTR)(b + RVA_INITCMDS) || *slot != (ULONG_PTR)(b + RVA_RUNCMD) ||
        memcmp(b + RVA_RUNCMD, runSig, sizeof runSig) || memcmp(b + RVA_EXOSTR_DTOR, dtorSig, sizeof dtorSig)) {
        jlog("vm: exe differs, not patched");
        return;
    }
    mm = GetModuleHandleA("NWN2_MemoryMgr64.dll");
    p_NewArr = mm ? (fnNewArr)GetProcAddress(mm, "??_U@YAPEAX_KPEBDH@Z") : NULL;
    if (!p_NewArr) { jlog("vm: no allocator"); return; }
    map_load(&g_ncs, L"ncs.tsv");
    if (!g_ncs.cap) return;
    for (i = 0; i < sizeof g_dispCmds / sizeof g_dispCmds[0]; i++)
        g_cmdArgs[g_dispCmds[i].id] = g_dispCmds[i].args;
    g_exe = b;
    p_ExoDtor = (fnExoDtor)(b + RVA_EXOSTR_DTOR);
    o_RunCmd = (fnRunCmd)*slot;
    VirtualProtect(slot, 8, PAGE_READWRITE, &op);
    *slot = (ULONG_PTR)my_RunCmd;
    VirtualProtect(slot, 8, op, &op);
    jlog("vm: RunCommand patched");
}

/* DllMain の時点ではまだ読まれていない DLL があるので、最初にファイルを開くときに入れる */
static volatile LONG g_vmOnce;
static void vm_lazy(void)
{
    if (!g_vmOnce && !InterlockedExchange(&g_vmOnce, 1))
        vm_install(GetModuleHandleW(NULL));
}

static void install(void)
{
    HMODULE exe = GetModuleHandleW(NULL);
    const char *crt = "api-ms-win-crt-stdio-l1-1-0.dll";
    int r[6];
    g_acp = GetACP();
    o_MB = MultiByteToWideChar;
    patch_iat(exe, "KERNEL32.dll", "MultiByteToWideChar", (void *)my_MB, (void **)&o_MB);
    r[0] = patch_iat(exe, "KERNEL32.dll", "CreateFileW", (void *)my_CFW, (void **)&o_CFW);
    r[1] = patch_iat(exe, "KERNEL32.dll", "CreateFileA", (void *)my_CFA, (void **)&o_CFA);
    r[2] = patch_iat(exe, "KERNEL32.dll", "CreateFile2", (void *)my_CF2, (void **)&o_CF2);
    patch_all_modules();
    r[3] = patch_iat(exe, crt, "_wfopen", (void *)my_wfopen, (void **)&o_wfopen);
    r[4] = patch_iat(exe, crt, "fopen", (void *)my_fopen, (void **)&o_fopen);
    r[5] = patch_iat(exe, crt, "fopen_s", (void *)my_fopen_s, (void **)&o_fopen_s);
    jlog("iat %d %d %d %d %d %d", r[0], r[1], r[2], r[3], r[4], r[5]);
#ifdef NWN2JP_TEST
    start_test(exe);
#endif
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID res)
{
    if (r == DLL_PROCESS_ATTACH) {
        wchar_t lp[MAX_PATH], *q;
        size_t i;
        DisableThreadLibraryCalls(h);
        g_self = h;
        InitializeCriticalSection(&g_logcs);
        InitializeCriticalSection(&g_uics);
        load_real_version();
        GetModuleFileNameW(h, g_dir, MAX_PATH);
        q = wcsrchr(g_dir, L'\\');
        if (q) *q = 0;
        /* ゲームのフォルダ = DLL のフォルダ */
        wcscpy_s(g_root, MAX_PATH, g_dir);
        for (i = 0; g_root[i]; i++) g_root[i] = g_root[i] == L'/' ? L'\\' : towlower(g_root[i]);
        wcscat_s(g_root, MAX_PATH, L"\\");
        g_rootLen = wcslen(g_root);
        wcscat_s(g_dir, MAX_PATH, L"\\nwn2jp");
        if (GetFileAttributesW(g_dir) == INVALID_FILE_ATTRIBUTES) return TRUE; /* 素の version.dll として働く */
#ifdef NWN2JP_TEST
        swprintf_s(lp, MAX_PATH, L"%s\\nwn2jp.log", g_dir);
        g_log = _wfopen(lp, L"w");
#else
        swprintf_s(lp, MAX_PATH, L"%s\\debug.txt", g_dir);
        if (GetFileAttributesW(lp) != INVALID_FILE_ATTRIBUTES) {
            swprintf_s(lp, MAX_PATH, L"%s\\nwn2jp.log", g_dir);
            g_log = _wfopen(lp, L"w");
        }
#endif
        install();
    }
    (void)res;
    return TRUE;
}

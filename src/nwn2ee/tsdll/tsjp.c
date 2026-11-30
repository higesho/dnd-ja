#define _CRT_SECURE_NO_WARNINGS
/*
 * Neverwinter Nights 2 Enhanced Edition 日本語化 ツールセット用 winmm.dll
 * - ゲームのフォルダ（NWN2ToolsetLauncher64.exe と同じ所）に置く。関数は全部 System の winmm.dll へ渡す
 * - ツールセットのときだけ、ゲームのフォルダの dialog.tlk を読む所を nwn2jp の日本語の TLK に差し替える
 *   （nwn2jp\dialog_ts.tlk があればそれを、なければ nwn2jp\files\localization\english\dialog.tlk を読む）
 * - スクリプトのコンパイラなどの wcstombs を ANSI で直すものに差し替える（日本語の名前のモジュール用）
 *   入れ物が足りずに名前が切れたときは、その名前でファイルを開く所で元の名前に戻す
 * - ゲーム本体など他のプログラムでは何もしない
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdarg.h>
#include <wchar.h>
#include "proxy_names.h"

void *g_mm[MM_N];

static void load_real_winmm(void)
{
    wchar_t p[MAX_PATH];
    HMODULE h;
    int i;
    GetSystemDirectoryW(p, MAX_PATH);
    wcscat_s(p, MAX_PATH, L"\\winmm.dll");
    h = LoadLibraryW(p);
    for (i = 0; i < MM_N; i++)
        g_mm[i] = h ? (void *)GetProcAddress(h, g_mmnames[i]) : NULL;
}

/* ---- 記録（nwn2jp\debug.txt があるときだけ nwn2jp\tsjp.log に書く） ---- */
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

static const char *u8(const wchar_t *w, char *b, int n)
{
    if (!WideCharToMultiByte(CP_UTF8, 0, w, -1, b, n, NULL, NULL)) b[0] = 0;
    return b;
}

static wchar_t g_dir[MAX_PATH];     /* nwn2jp フォルダ */
static wchar_t g_tlkSrc[MAX_PATH];  /* 元の dialog.tlk（小文字） */
static wchar_t g_tlkJa[MAX_PATH];   /* 差し替える TLK */

/* ---- CreateFileW ---- */
typedef HANDLE (WINAPI *CFW_t)(LPCWSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
static CFW_t o_CFW;

/* ---- wcstombs で切れた名前の対応表 ----
   スクリプトのコンパイラは出力先のフォルダ名を「文字数」ぶんのバイトの入れ物に直すので、日本語の字（2 バイト）が
   あると後ろが切れる。切れた名前（広い文字に戻したもの）と元の名前を覚えておき、ファイルを開くときに元へ戻す */
#define TR_N 16
static struct { wchar_t cut[MAX_PATH]; wchar_t full[MAX_PATH]; } g_tr[TR_N];
static int g_trN, g_trNext;
static CRITICAL_SECTION g_trcs;

static void tr_add(const char *cut, const wchar_t *full)
{
    wchar_t w[MAX_PATH];
    int i;
    if (wcslen(full) >= MAX_PATH) return;
    if (!MultiByteToWideChar(CP_ACP, 0, cut, -1, w, MAX_PATH) || !w[0]) return;
    EnterCriticalSection(&g_trcs);
    for (i = 0; i < g_trN; i++)
        if (!wcscmp(g_tr[i].cut, w) && !wcscmp(g_tr[i].full, full)) { LeaveCriticalSection(&g_trcs); return; }
    wcscpy_s(g_tr[g_trNext].cut, MAX_PATH, w);
    wcscpy_s(g_tr[g_trNext].full, MAX_PATH, full);
    g_trNext = (g_trNext + 1) % TR_N;
    if (g_trN < TR_N) g_trN++;
    LeaveCriticalSection(&g_trcs);
}

/* n が切れた名前で始まり、続きが \ か / なら、元の名前に直したものを out に入れて 1 を返す */
static int tr_fix(const wchar_t *n, wchar_t *out, size_t outn)
{
    int i, r = 0;
    if (!g_trN) return 0;
    EnterCriticalSection(&g_trcs);
    for (i = 0; i < g_trN && !r; i++) {
        size_t k = wcslen(g_tr[i].cut);
        if (_wcsnicmp(n, g_tr[i].cut, k) || (n[k] != L'\\' && n[k] != L'/')) continue;
        if (swprintf_s(out, outn, L"%s%s", g_tr[i].full, n + k) < 0) continue;
        r = 1;
    }
    LeaveCriticalSection(&g_trcs);
    if (r) {
        /* 切れた名前のフォルダが本当にあるなら直さない */
        wchar_t d[MAX_PATH * 2], *q;
        wcscpy_s(d, MAX_PATH * 2, n);
        q = wcsrchr(d, L'\\');
        if (!q) q = wcsrchr(d, L'/');
        if (q) *q = 0;
        if (GetFileAttributesW(d) != INVALID_FILE_ATTRIBUTES) r = 0;
    }
    return r;
}

static HANDLE WINAPI my_CFW(LPCWSTR n, DWORD acc, DWORD sh, LPSECURITY_ATTRIBUTES sa, DWORD cd, DWORD fl, HANDLE t)
{
    wchar_t fixed[MAX_PATH * 2];
    if (n && tr_fix(n, fixed, MAX_PATH * 2)) {
        if (g_log) { char b[1024]; jlog("fix -> %s", u8(fixed, b, 1024)); }
        n = fixed;
    }
    if (g_log && n) {
        size_t k = wcslen(n);
        if (k > 4 && (!_wcsicmp(n + k - 4, L".tlk") || !_wcsicmp(n + k - 4, L".zip") || !_wcsicmp(n + k - 4, L".ncs") || !_wcsicmp(n + k - 4, L".nss"))) { char b[1024]; jlog("open %s acc=%x", u8(n, b, 1024), acc); }
    }
    if (n && !(acc & (GENERIC_WRITE | FILE_WRITE_DATA | FILE_APPEND_DATA)) && cd == OPEN_EXISTING) {
        size_t k = wcslen(n);
        if (k >= 10 && !_wcsicmp(n + k - 10, L"dialog.tlk")) {
            wchar_t full[MAX_PATH * 2];
            DWORD m = GetFullPathNameW(n, MAX_PATH * 2, full, NULL);
            if (m && m < MAX_PATH * 2) {
                wchar_t *q;
                for (q = full; *q; q++) *q = *q == L'/' ? L'\\' : towlower(*q);
                if (!wcscmp(full, g_tlkSrc)) {
                    jlog("tlk -> %ls", g_tlkJa);
                    return o_CFW(g_tlkJa, acc, sh, sa, cd, fl, t);
                }
            }
        }
    }
    return o_CFW(n, acc, sh, sa, cd, fl, t);
}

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

static int is_toolset(void)
{
    wchar_t exe[MAX_PATH], *b;
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    b = wcsrchr(exe, L'\\');
    b = b ? b + 1 : exe;
    return !_wcsicmp(b, L"NWN2ToolsetLauncher64.exe");
}

static void install(void)
{
    /* .NET の FileStream も含め、kernel32 の CreateFileW を通るものを捕まえる */
    int n = patch_iat_any(GetModuleHandleW(L"kernel32.dll"), "CreateFileW", (void *)my_CFW, (void **)&o_CFW);
    n += patch_iat_any(GetModuleHandleW(NULL), "CreateFileW", (void *)my_CFW, (void **)&o_CFW);
    if (GetModuleHandleW(L"ucrtbase.dll"))
        n += patch_iat_any(GetModuleHandleW(L"ucrtbase.dll"), "CreateFileW", (void *)my_CFW, (void **)&o_CFW);
    jlog("install %d, src=%ls ja=%ls", n, g_tlkSrc, g_tlkJa);
}

/* ---- wcstombs ----
   スクリプトのコンパイラ（managednwscript64.dll）などは、パスを CRT の wcstombs で狭い文字に直す。
   CRT のロケールは "C" のままなので日本語の字が直せず、日本語の名前のモジュールではフォルダ名が落ちて
   コンパイルしたスクリプトが一つ上のフォルダに書かれる。ANSI（日本語の Windows では cp932）で直す */
static size_t __cdecl my_wcstombs(char *dst, const wchar_t *src, size_t n)
{
    int k;
    if (!src) return (size_t)-1;
    k = WideCharToMultiByte(CP_ACP, 0, src, -1, NULL, 0, NULL, NULL);
    if (k <= 0) return (size_t)-1;
    if (g_log) { char b[1024]; jlog("wcstombs %s n=%d dst=%p", u8(src, b, 1024), (int)n, dst); }
    if (!dst) return (size_t)(k - 1);
    if ((size_t)k <= n) {
        WideCharToMultiByte(CP_ACP, 0, src, -1, dst, (int)n, NULL, NULL);
        return (size_t)(k - 1);
    } else {
        /* 入りきらないときは n バイトまで（終わりの NUL は付けない、字の途中では切らない） */
        char *tmp = (char *)HeapAlloc(GetProcessHeap(), 0, k);
        size_t i = 0;
        if (!tmp) return (size_t)-1;
        WideCharToMultiByte(CP_ACP, 0, src, -1, tmp, k, NULL, NULL);
        while (i < n) {
            size_t step = IsDBCSLeadByte((BYTE)tmp[i]) ? 2 : 1;
            if (i + step > n) break;
            i += step;
        }
        memcpy(dst, tmp, i);
        if (i < n) memset(dst + i, 0, n - i);
        if (i < (size_t)(k - 1)) {
            /* 切れた：あとでファイルを開くときに元の名前へ戻せるよう覚えておく */
            tmp[i] = 0;
            tr_add(tmp, src);
            if (g_log) { char b[1024]; jlog("cut %d/%d %s", (int)i, k - 1, u8(src, b, 1024)); }
        }
        HeapFree(GetProcessHeap(), 0, tmp);
        return i;
    }
}

static void *o_wcstombs;
static int g_wcsDone;

static void patch_wcstombs(void)
{
    static const wchar_t *mods[] = {L"managednwscript64.dll", L"ManagedResourceInterface64.dll", L"NWN2ToolsetRenderer64.dll"};
    int i;
    for (i = 0; i < 3; i++) {
        HMODULE m;
        if (g_wcsDone & (1 << i)) continue;
        m = GetModuleHandleW(mods[i]);
        if (!m) continue;
        g_wcsDone |= 1 << i;
        jlog("wcstombs %ls %d", mods[i], patch_iat_any(m, "wcstombs", (void *)my_wcstombs, &o_wcstombs));
    }
}

/* DLL は後から読まれるので、しばらくの間読まれたかを見て回る */
static DWORD WINAPI watch_thread(LPVOID p)
{
    int t;
    (void)p;
    for (t = 0; t < 600 && g_wcsDone != 7; t++) {
        patch_wcstombs();
        Sleep(200);
    }
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID res)
{
    if (r == DLL_PROCESS_ATTACH) {
        wchar_t root[MAX_PATH], lp[MAX_PATH], *q;
        DisableThreadLibraryCalls(h);
        InitializeCriticalSection(&g_logcs);
        InitializeCriticalSection(&g_trcs);
        load_real_winmm();
        if (!is_toolset()) return TRUE;
        GetModuleFileNameW(h, root, MAX_PATH);
        q = wcsrchr(root, L'\\');
        if (q) *q = 0;
        swprintf_s(g_dir, MAX_PATH, L"%s\\nwn2jp", root);
        if (GetFileAttributesW(g_dir) == INVALID_FILE_ATTRIBUTES) return TRUE;
        swprintf_s(lp, MAX_PATH, L"%s\\debug.txt", g_dir);
        if (GetFileAttributesW(lp) != INVALID_FILE_ATTRIBUTES) {
            swprintf_s(lp, MAX_PATH, L"%s\\tsjp.log", g_dir);
            g_log = _wfopen(lp, L"w");
        }
        patch_wcstombs();
        CloseHandle(CreateThread(NULL, 0, watch_thread, NULL, 0, NULL));
        swprintf_s(g_tlkSrc, MAX_PATH, L"%s\\dialog.tlk", root);
        for (q = g_tlkSrc; *q; q++) *q = *q == L'/' ? L'\\' : towlower(*q);
        swprintf_s(g_tlkJa, MAX_PATH, L"%s\\dialog_ts.tlk", g_dir);
        if (GetFileAttributesW(g_tlkJa) == INVALID_FILE_ATTRIBUTES)
            swprintf_s(g_tlkJa, MAX_PATH, L"%s\\files\\localization\\english\\dialog.tlk", g_dir);
        if (GetFileAttributesW(g_tlkJa) == INVALID_FILE_ATTRIBUTES) return TRUE;
        install();
    }
    (void)res;
    return TRUE;
}

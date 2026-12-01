#define _CRT_SECURE_NO_WARNINGS
/*
 * Neverwinter Nights: Enhanced Edition 日本語表示 (version.dll)
 *
 * - 本体の文字列を UTF-8 として扱う（ToUTF8/FromUTF8 を素通しに）
 * - TTF フォントの字の表に日本語の字を足す（GetTTFTexture の差し替え）
 * - 文字の描画・幅・折り返し・カーソル位置を UTF-8 の 1 文字単位で行う
 * - lang\en\data\dialog.tlk を nwnjp\dialog.tlk に読み替える
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <intrin.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <stddef.h>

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
static wchar_t g_dir[MAX_PATH];     /* nwnjp フォルダ（末尾に \ なし） */
static FILE *g_log;

static void jlog(const char *fmt, ...)
{
    va_list ap;
    if (!g_log) return;
    va_start(ap, fmt);
    vfprintf(g_log, fmt, ap);
    va_end(ap);
    fputc('\n', g_log);
    fflush(g_log);
}

/* ---- 本体の関数 ---- */
typedef unsigned char u8;
typedef struct { float x, y, z; } Vec;
typedef struct { u8 *pix; int h; int w; Vec *ul; Vec *lr; int count; int base; } TTFData;

typedef void (*fnLoad)(void *self, float size, int *cps, int n, float a, float b, float c, TTFData *out);
typedef void *(*fnTTFCtor)(void *self, const char *name);
typedef void (*fnTTFDtor)(void *self);
typedef void (*fnEnhance)(void *self, const u8 *bmp, unsigned total, unsigned w, unsigned h, unsigned idx,
                          float a, float b, float c, u8 *col, u8 *al);
typedef void (*fnBuild)(void *tex);
typedef void (*fnColor)(float r, float g, float b, float a);
typedef void *(*fnGetToken)(unsigned cap, unsigned b, unsigned attr);
typedef float *(*fnGetVData)(void *vs);
typedef void (*fnCommit)(void *vs, unsigned n, unsigned z);
typedef void (*fnRender)(void *vs, int prim, unsigned n, unsigned z);
typedef void (*fnAlign)(float *v);
typedef int (*fnMarkup)(void *self, const char *s, void **pfont, float *col);
typedef void *(*fnAssign)(void *str, const char *s, size_t n);
typedef void *(*fnStrConv)(void *out, const char *in, int loc);
typedef void *(*fnAlloc)(size_t n);
typedef void (*fnFree)(void *p);

static fnLoad p_Load;
static fnTTFCtor p_TTFCtor;
static fnTTFDtor p_TTFDtor;
static fnEnhance p_Enhance;
static fnBuild p_Build;
static fnColor p_Color;
static fnGetToken p_GetToken;
static fnGetVData p_GetVData;
static fnCommit p_Commit;
static fnRender p_Render;
static fnAlign p_Align;
static fnMarkup p_Markup;
static fnAssign p_Assign;
static fnStrConv o_ToUTF8, o_FromUTF8;
static fnAlloc p_Alloc;
static fnFree p_Free;
static float *g_savedCol;

/* ---- 字の番号 ---- */
#define NOGLYPH 0xFFFF
static unsigned short g_cp2idx[65536];
static int g_njp;                 /* 足す字の数 */
static unsigned short *g_jpcps;   /* 足す字（番号順） */
static int g_mapReady;

static int is_cjk(unsigned cp)
{
    return (cp >= 0x2E80 && cp <= 0x9FFF) || (cp >= 0xF900 && cp <= 0xFAFF) || (cp >= 0xFF00 && cp <= 0xFFEF);
}

static const unsigned short NOSTART[] = {
    0x3001, 0x3002, 0xFF0C, 0xFF0E, 0x30FB, 0xFF1A, 0xFF1B, 0xFF1F, 0xFF01, 0x30FC, 0x300D, 0x300F, 0xFF09,
    0x3011, 0x3015, 0xFF3D, 0xFF5D, 0x3009, 0x300B, 0x3041, 0x3043, 0x3045, 0x3047, 0x3049, 0x3063, 0x3083,
    0x3085, 0x3087, 0x308E, 0x30A1, 0x30A3, 0x30A5, 0x30A7, 0x30A9, 0x30C3, 0x30E3, 0x30E5, 0x30E7, 0x30EE,
    0x30F5, 0x30F6, 0x3005, 0x2026, 0x2025, 0x301C, 0xFF5E, 0x309D, 0x309E, 0x30FD, 0x30FE, 0x2015, 0x2010,
    0x2019, 0x201D, 0x3019, 0x3017, 0xFF60, 0x0021, 0x003F, 0x0029, 0x005D, 0x007D, 0x002C, 0x002E, 0x003A,
    0x003B, 0};
static const unsigned short NOEND[] = {
    0x300C, 0x300E, 0xFF08, 0x3010, 0x3014, 0xFF3B, 0xFF5B, 0x3008, 0x300A, 0x2018, 0x201C, 0x3018, 0x3016,
    0x0028, 0x005B, 0x007B, 0};

static int in_set(const unsigned short *s, unsigned cp)
{
    for (; *s; s++)
        if (*s == cp) return 1;
    return 0;
}

/* s[i] から 1 文字読む。戻り値はバイト数。*glyph に字の番号、*cp に符号位置 */
static int next_char(const u8 *s, int i, int len, int *glyph, unsigned *cpo)
{
    unsigned c = s[i], cp;
    int n;
    if (c < 0x80) {
        *glyph = c;
        *cpo = c;
        return 1;
    }
    if (c >= 0xC2 && c <= 0xDF && i + 1 < len && (s[i + 1] & 0xC0) == 0x80) {
        cp = ((c & 0x1F) << 6) | (s[i + 1] & 0x3F);
        n = 2;
    } else if (c >= 0xE0 && c <= 0xEF && i + 2 < len && (s[i + 1] & 0xC0) == 0x80 && (s[i + 2] & 0xC0) == 0x80) {
        cp = ((c & 0x0F) << 12) | ((s[i + 1] & 0x3F) << 6) | (s[i + 2] & 0x3F);
        if (cp < 0x800) goto single;
        n = 3;
    } else if (c >= 0xF0 && c <= 0xF4 && i + 3 < len && (s[i + 1] & 0xC0) == 0x80 && (s[i + 2] & 0xC0) == 0x80 &&
               (s[i + 3] & 0xC0) == 0x80) {
        cp = 0xFFFD;
        n = 4;
    } else {
    single:
        *glyph = c; /* 1 バイトの cp1252 の字として扱う */
        *cpo = c;
        return 1;
    }
    *cpo = cp;
    if (g_mapReady && cp < 65536 && g_cp2idx[cp] != NOGLYPH)
        *glyph = g_cp2idx[cp];
    else
        *glyph = '?';
    return n;
}

/* ---- CAurFontInfo ---- */
#define FI_SIZE(f) (*(float *)((char *)(f) + 0x04))
#define FI_BASE(f) (*(float *)((char *)(f) + 0x08))
#define FI_SCALE(f) (*(float *)((char *)(f) + 0x0c))
#define FI_SPACE(f) (*(float *)((char *)(f) + 0x10))
#define FI_YOFF(f) (*(float *)((char *)(f) + 0x14))
#define FI_UL(f) (*(Vec **)((char *)(f) + 0x20))
#define FI_ULN(f) (*(int *)((char *)(f) + 0x28))
#define FI_LR(f) (*(Vec **)((char *)(f) + 0x30))
#define FI_LRN(f) (*(int *)((char *)(f) + 0x38))
#define FI_DBCS(f) (*(int *)((char *)(f) + 0x40))
#define FI_DBCSW(f) (*(float *)((char *)(f) + 0x44))
#define FI_TTF(f) (*(u8 *)((char *)(f) + 0x68))
#define FI_DIRTY(f) (*(u8 *)((char *)(f) + 0x69))
#define FONT_INFO(self) (*(char **)((char *)(self) + 0x28))
#define FONT_TEX(self) (*(void **)((char *)(self) + 0x30))

static void __fastcall my_GetSymbolCoords(char *info, int idx, Vec *ul, Vec *lr)
{
    if ((FI_TTF(info) && FI_DIRTY(info)) || idx < 0 || idx >= FI_ULN(info) || idx >= FI_LRN(info)) {
        ul->x = ul->y = ul->z = 0;
        lr->x = lr->y = lr->z = 0;
        return;
    }
    *ul = FI_UL(info)[idx];
    *lr = FI_LR(info)[idx];
}

typedef int (*fnVBool)(void *);

static void ensure_built(void *self)
{
    void *tex = FONT_TEX(self);
    char *info = FONT_INFO(self);
    fnVBool ready = (*(fnVBool **)tex)[6];
    if (!ready(tex) || (FI_TTF(info) && FI_DIRTY(info)))
        p_Build(tex);
}

/* ---- 描画 ---- */
static const char *ui_lookup(const char *s, size_t n);
static void *s_vs;
static unsigned s_cap;

#ifdef NWNJP_TEST
/* 試験版: 描いた英語の文を drawn.txt に一度ずつ書く（未訳の洗い出し用） */
static unsigned g_drawnH[16384];
static void drawn_log(const char *str, int len)
{
    unsigned h = 2166136261u, k;
    int i, alpha = 0;
    if (len < 3 || len > 200) return;
    for (i = 0; i < len; i++) {
        unsigned char c = (unsigned char)str[i];
        if (c >= 0x80 || c < 0x20) return;
        if ((c | 0x20) >= 'a' && (c | 0x20) <= 'z') alpha++;
        h = (h ^ c) * 16777619u;
    }
    if (alpha < 3) return;
    if (!h) h = 1;
    for (k = h & 16383; g_drawnH[k]; k = (k + 1) & 16383)
        if (g_drawnH[k] == h) return;
    g_drawnH[k] = h;
    {
        wchar_t fp[MAX_PATH];
        FILE *f;
        swprintf_s(fp, MAX_PATH, L"%s\\drawn.txt", g_dir);
        f = _wfopen(fp, L"ab");
        if (f) { fwrite(str, 1, len, f); fputc('\n', f); fclose(f); }
    }
}
#endif

static int __fastcall my_TextOut(void *self, const char *str, int len)
{
    const u8 *s;
#ifdef NWNJP_TEST
    if (str && len > 0) drawn_log(str, len);
#endif
    /* 本体に直に書かれた英語や、セーブの一覧の冒険の名前（判定やファイル名にも使うので中身は変えない）を、
       描くときだけ ui_text.tsv の訳に置き換える */
    if (str && len > 0 && len < 64) {
        const char *j = ui_lookup(str, (size_t)len);
        if (j) {
            str = j;
            len = (int)strlen(j);
        }
    }
    s = (const u8 *)str;
    char *info = FONT_INFO(self);
    float x = 0, top, bot, col[4];
    float *v;
    unsigned nv = 0, need;
    int i;
    Vec ul = {0, 0, 0}, lr = {0, 0, 0};

    if (FI_DBCS(info)) return 0;
    if (!FONT_TEX(self)) return 0;
    ensure_built(self);
    info = FONT_INFO(self);
    top = FI_BASE(info) - FI_SIZE(info) + FI_YOFF(info);
    bot = FI_YOFF(info) + FI_BASE(info);
    memcpy(col, g_savedCol, sizeof col);
    p_Color(col[0], col[1], col[2], col[3]);

    need = (unsigned)(len > 0 ? len : 0) * 6;
    if (!s_vs || s_cap < need) {
        unsigned c = s_cap ? s_cap : 1024;
        while (c < need) c *= 2;
        s_cap = c;
        s_vs = p_GetToken(s_cap, 0, 0x804);
    }
    v = p_GetVData(s_vs);

    for (i = 0; i < len;) {
        int glyph, n;
        unsigned cp;
        float uw, left, right;
        n = next_char(s, i, len, &glyph, &cp);
        my_GetSymbolCoords(info, glyph, &ul, &lr);
        if (s[i] == '<') {
            void *nf = NULL;
            int m = p_Markup(self, (const char *)s + i, &nf, col);
            if (m > 1) {
                if (i > 0 && nv > 0) {
                    p_Commit(s_vs, nv, 0);
                    p_Render(s_vs, 3, nv, 0);
                    nv = 0;
                    v = p_GetVData(s_vs);
                }
                p_Color(col[0], col[1], col[2], col[3]);
                memcpy(g_savedCol, col, sizeof col);
                i += m;
                continue;
            }
        }
        info = FONT_INFO(self);
        uw = lr.x - ul.x;
        if (FI_TTF(info)) {
            float sc = FI_SCALE(info), xo = sc * ul.z;
            left = x + xo;
            right = uw * sc + x + xo;
            x = lr.z * sc + x;
        } else {
            left = x;
            right = uw * FI_SCALE(info) + x;
            x = right;
        }
        {
            float *q = v + nv * 5;
            q[0] = left;  q[1] = top; q[2] = 0; q[3] = ul.x; q[4] = lr.y;
            q[5] = right; q[6] = top; q[7] = 0; q[8] = lr.x; q[9] = lr.y;
            q[10] = left; q[11] = bot; q[12] = 0; q[13] = ul.x; q[14] = ul.y;
            q[15] = left; q[16] = bot; q[17] = 0; q[18] = ul.x; q[19] = ul.y;
            q[20] = right; q[21] = top; q[22] = 0; q[23] = lr.x; q[24] = lr.y;
            q[25] = right; q[26] = bot; q[27] = 0; q[28] = lr.x; q[29] = ul.y;
            nv += 6;
        }
        x += FI_SPACE(info);
        p_Align(&x);
        i += n;
        (void)cp;
    }
    if (nv > 0) {
        p_Commit(s_vs, nv, 0);
        p_Render(s_vs, 3, nv, 0);
    }
    return len;
}

/* ---- 幅と折り返し ---- */
#define SI_TEXT(it) (*(const char **)((char *)(it) + 0x08))
#define SI_LEN(it) (*(int *)((char *)(it) + 0x14))
#define SI_W(it) (*(float *)((char *)(it) + 0x1c))
#define SI_F20(it) (*(float *)((char *)(it) + 0x20))
#define SI_F24(it) (*(float *)((char *)(it) + 0x24))

static float glyph_width(char *info, int glyph, unsigned char c)
{
    Vec ul = {0, 0, 0}, lr = {0, 0, 0};
    if (FI_DBCS(info) && c > 0x7f) return FI_DBCSW(info);
    my_GetSymbolCoords(info, glyph, &ul, &lr);
    if (FI_TTF(info)) return FI_SCALE(info) * lr.z;
    return (lr.x - ul.x) * FI_SCALE(info);
}

static char __fastcall my_CalcVisible(void *self, void *item, float maxw, char wrap)
{
    const u8 *s;
    char *info;
    int n, i, lastBreak = 0, prevCjk = 0;
    unsigned prevCp = 0;
    float x = 0, wAtBreak = 0, h;

    if (!FONT_TEX(self)) return 0;
    ensure_built(self);
    info = FONT_INFO(self);
    h = FI_YOFF(info) + FI_BASE(info);
    if (h > SI_F24(item)) SI_F24(item) = h;
    info = FONT_INFO(self);
    if (FI_SIZE(info) - FI_BASE(info) + FI_YOFF(info) > SI_F20(item) - SI_F24(item))
        SI_F20(item) = FI_SIZE(info) + SI_F24(item) - FI_BASE(info) + FI_YOFF(info);

    s = (const u8 *)SI_TEXT(item);
    n = (int)strlen((const char *)s);
    SI_W(item) = 0;
    if (maxw == 0.0f) maxw = 1000000.0f;
    else maxw += 1e-5f;

    /* 描くときだけ置き換える文（ui_text.tsv）は、置き換えた文の幅で中央寄せなどが合うようにする。
       長さは元の文のまま（my_TextOut が丸ごと一致で置き換える） */
    if (n > 0 && n < 64) {
        const u8 *r = (const u8 *)ui_lookup((const char *)s, (size_t)n);
        if (r) {
            int rn = (int)strlen((const char *)r);
            float rw = 0;
            x = 0;
            for (i = 0; i < rn;) {
                int glyph;
                unsigned cp;
                int cl = next_char(r, i, rn, &glyph, &cp);
                info = FONT_INFO(self);
                rw = glyph_width(info, glyph, r[i]) + x;
                info = FONT_INFO(self);
                x = rw + FI_SPACE(info);
                p_Align(&x);
                i += cl;
            }
            if (rw <= maxw) {
                SI_W(item) = rw;
                SI_LEN(item) = n;
                return 0;
            }
            x = 0;
            i = 0;
        }
    }

    for (i = 0; i < n;) {
        int glyph, cl;
        unsigned cp;
        unsigned char c = s[i];
        float w;
        if (c == '<') {
            float tmp[4] = {1, 1, 1, 1};
            void *nf = NULL;
            int m = p_Markup(self, (const char *)s + i, &nf, tmp);
            if (m > 1) {
                if (nf != self) {
                    if (!nf || !FONT_TEX(nf)) return 0;
                    ensure_built(nf);
                    my_CalcVisible(nf, item, maxw, wrap);
                }
                i += m;
                continue;
            }
        }
        cl = next_char(s, i, n, &glyph, &cp);
        if (c == ' ') {
            lastBreak = i;
            wAtBreak = x;
        } else if (i > 0 && (is_cjk(cp) || prevCjk) && !in_set(NOSTART, cp) && !in_set(NOEND, prevCp) &&
                   prevCp != ' ') {
            lastBreak = i;
            wAtBreak = x;
        }
        info = FONT_INFO(self);
        w = glyph_width(info, glyph, c) + x;
        x = w;
        if (w > maxw || c == '\n') {
            SI_LEN(item) = i;
            if (wrap && lastBreak && w > maxw) {
                SI_W(item) = wAtBreak;
                SI_LEN(item) = lastBreak;
                return 0;
            }
            if (c == '\n') return 0;
            return lastBreak ? 0 : 1;
        }
        SI_W(item) = w;
        info = FONT_INFO(self);
        x = w + FI_SPACE(info);
        p_Align(&x);
        prevCjk = is_cjk(cp);
        prevCp = cp;
        i += cl;
    }
    SI_LEN(item) = n;
    return 0;
}

/* ---- カーソル ---- */
static void __fastcall my_UpdateCaret(void *self, char *caret, const char *str, float tx, char flag)
{
    const u8 *s = (const u8 *)str;
    int n = (int)strlen(str), i = 0, idx = *(int *)(caret + 0xc);
    float x = 0;
    while (i < n) {
        char *info = FONT_INFO(self);
        int glyph, cl;
        unsigned cp;
        float w;
        cl = next_char(s, i, n, &glyph, &cp);
        w = glyph_width(info, glyph, s[i]);
        if (w * 0.5f + x > tx || (i <= idx && idx < i + cl) || (!flag && s[i] == '\n')) {
            *(float *)(caret + 0x10) = x;
            *(int *)(caret + 0xc) = i;
            return;
        }
        x = x + (FI_SPACE(info) + w);
        p_Align(&x);
        i += cl;
    }
    *(float *)(caret + 0x10) = x;
    *(int *)(caret + 0xc) = n;
}

/* ---- 字の表 ---- */
static HDC s_dc;
static int s_fontOk;
static float g_emScale = 0.80f;
static float g_yShift = 0.0f;

static void add_glyphs_ttf(void *obj, float size, float a, float b, float c, TTFData *out)
{
    int W = out->w, H0 = out->h, base = out->base, n0 = out->count;
    int cellH = (int)(size + 0.999f) + 2;
    int rowH = cellH + 2;
    int rows, perRow, i, x, y, Hn, Hj, total;
    u8 *cov, *pix;
    Vec *ul, *lr;
    HFONT hf, old;
    MAT2 mat = {{0, 1}, {0, 0}, {0, 0}, {0, 1}};
    TEXTMETRICW tm;
    int em = (int)(size * g_emScale + 0.5f);
    static u8 gbuf[256 * 256];

    if (!s_fontOk || g_njp <= 0 || W <= 0 || H0 <= 0 || em < 4) return;
    perRow = W / (em + 4);
    if (perRow < 1) return;
    rows = (g_njp + perRow - 1) / perRow;
    Hj = rows * rowH;
    Hn = 1;
    while (Hn < H0 + Hj) Hn *= 2;
    Hj = Hn - H0;

    cov = (u8 *)calloc((size_t)W * Hj, 1);
    pix = (u8 *)p_Alloc((size_t)W * Hn * 4);
    ul = (Vec *)p_Alloc(sizeof(Vec) * (n0 + g_njp));
    lr = (Vec *)p_Alloc(sizeof(Vec) * (n0 + g_njp));
    if (!cov || !pix || !ul || !lr) {
        jlog("alloc failed");
        free(cov);
        return;
    }
    memset(pix, 0, (size_t)W * Hn * 4);
    memcpy(pix, out->pix, (size_t)W * H0 * 4);
    for (i = 0; i < n0; i++) {
        ul[i] = out->ul[i];
        lr[i] = out->lr[i];
        ul[i].y = ul[i].y * H0 / Hn;
        lr[i].y = lr[i].y * H0 / Hn;
    }

    hf = CreateFontW(-em, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, OUT_TT_ONLY_PRECIS, CLIP_DEFAULT_PRECIS,
                     ANTIALIASED_QUALITY, DEFAULT_PITCH, L"BIZ UDPGothic");
    old = (HFONT)SelectObject(s_dc, hf);
    GetTextMetricsW(s_dc, &tm);

    x = 1;
    y = 0;
    for (i = 0; i < g_njp; i++) {
        GLYPHMETRICS gm;
        DWORD sz;
        int gw, gh, pitch, gx, gy, ty;
        unsigned cp = g_jpcps[i];
        Vec *u = &ul[n0 + i], *l = &lr[n0 + i];
        memset(&gm, 0, sizeof gm);
        sz = GetGlyphOutlineW(s_dc, cp, GGO_GRAY8_BITMAP, &gm, 0, NULL, &mat);
        if (sz == GDI_ERROR) {
            memset(&gm, 0, sizeof gm);
            gm.gmCellIncX = (short)(em / 2);
            sz = 0;
        }
        gw = sz ? (int)gm.gmBlackBoxX : 0;
        gh = sz ? (int)gm.gmBlackBoxY : 0;
        if (x + gw + 4 > W) {
            x = 1;
            y += rowH;
        }
        if (sz && sz <= sizeof gbuf) {
            GetGlyphOutlineW(s_dc, cp, GGO_GRAY8_BITMAP, &gm, sz, gbuf, &mat);
            pitch = (gw + 3) & ~3;
            ty = base - gm.gmptGlyphOrigin.y + (int)g_yShift;
            for (gy = 0; gy < gh; gy++) {
                int yy = y + 1 + ty + gy;
                if (yy < y || yy >= y + rowH || yy >= Hj) continue;
                for (gx = 0; gx < gw; gx++) {
                    unsigned v = gbuf[gy * pitch + gx];
                    cov[(size_t)yy * W + x + gx] = (u8)(v >= 64 ? 255 : v * 4);
                }
            }
        } else {
            gw = 0;
        }
        /* 元の Load と同じ式で座標を作る（y は字の表全体での位置） */
        u->x = (x - 0.5f) / W;
        u->y = (H0 + y + 1 + 0.5f) / Hn;
        u->z = (gm.gmptGlyphOrigin.x - 0.5f) / W;
        l->x = (x + gw + 1.5f) / W;
        l->y = (H0 + y + 1 + size + 0.5f) / Hn;
        l->z = (float)gm.gmCellIncX / W;
        x += gw + 4;
    }
    SelectObject(s_dc, old);
    DeleteObject(hf);

    total = W * Hj;
    for (i = 0; i < total; i++) {
        u8 cc = 0, al = 0;
        if (!cov[i]) {
            /* 周りも空なら計算を省く */
            int k = i, w = W;
            if ((k < 1 || !cov[k - 1]) && (k + 1 >= total || !cov[k + 1]) && (k < w || !cov[k - w]) &&
                (k + w >= total || !cov[k + w]) && (k < w + 1 || !cov[k - w - 1]) && (k < w - 1 || !cov[k - w + 1]) &&
                (k + w - 1 >= total || !cov[k + w - 1]) && (k + w + 1 >= total || !cov[k + w + 1]))
                continue;
        }
        p_Enhance(obj, cov, total, W, Hj, i, a, b, c, &cc, &al);
        {
            u8 *p = pix + ((size_t)W * H0 + i) * 4;
            p[0] = p[1] = p[2] = cc;
            p[3] = al;
        }
    }
    free(cov);

    p_Free(out->pix);
    p_Free(out->ul);
    p_Free(out->lr);
    out->pix = pix;
    out->h = Hn;
    out->ul = ul;
    out->lr = lr;
    out->count = n0 + g_njp;
    jlog("font size %.1f: W=%d H %d->%d glyphs %d", size, W, H0, Hn, out->count);
}

static void __fastcall my_GetTTFTexture(const char *name, float size, int *cps, int n, float a, float b, float c,
                                        TTFData *out)
{
    __declspec(align(16)) char obj[0x200];
    int i;
    p_TTFCtor(obj, name);
    p_Load(obj, size, cps, n, a, b, c, out);
    if (!g_mapReady && n == 256) {
        for (i = 255; i >= 0; i--)
            if (cps[i] >= 0 && cps[i] < 65536) g_cp2idx[cps[i]] = (unsigned short)i;
        for (i = 0; i < g_njp; i++) g_cp2idx[g_jpcps[i]] = (unsigned short)(256 + i);
        g_mapReady = 1;
    }
    if (out->pix && n == 256) add_glyphs_ttf(obj, size, a, b, c, out);
    p_TTFDtor(obj);
}

/* ---- 文字コード変換 ---- */
static int utf8_highvalid(const u8 *s)
{
    int high = 0;
    while (*s) {
        unsigned c = *s;
        if (c < 0x80) { s++; continue; }
        high = 1;
        if (c >= 0xC2 && c <= 0xDF) {
            if ((s[1] & 0xC0) != 0x80) return 0;
            s += 2;
        } else if (c >= 0xE0 && c <= 0xEF) {
            if ((s[1] & 0xC0) != 0x80 || (s[2] & 0xC0) != 0x80) return 0;
            s += 3;
        } else if (c >= 0xF0 && c <= 0xF4) {
            if ((s[1] & 0xC0) != 0x80 || (s[2] & 0xC0) != 0x80 || (s[3] & 0xC0) != 0x80) return 0;
            s += 4;
        } else
            return 0;
    }
    return high;
}

static void str_copy(void *out, const char *in)
{
    unsigned char *o = (unsigned char *)out;
    memset(o, 0, 32);
    *(size_t *)(o + 0x18) = 15;
    p_Assign(out, in, strlen(in));
}

static void *__fastcall my_ToUTF8(void *out, const char *in, int loc)
{
    if (in && *in && utf8_highvalid((const u8 *)in)) {
        str_copy(out, in);
        return out;
    }
    return o_ToUTF8(out, in, loc);
}

static void *__fastcall my_FromUTF8(void *out, const char *in, int loc)
{
    if (in && *in && utf8_highvalid((const u8 *)in)) {
        str_copy(out, in);
        return out;
    }
    return o_FromUTF8(out, in, loc);
}

/* ---- dialog.tlk の読み替え ---- */
static wchar_t g_tlkW[MAX_PATH];
static char g_tlkA[MAX_PATH];
static int g_haveTlk;
typedef HANDLE(WINAPI *fnCFW)(LPCWSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
typedef HANDLE(WINAPI *fnCFA)(LPCSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
static fnCFW o_CFW;
static fnCFA o_CFA;

static int ends_w(const wchar_t *p, const wchar_t *suf)
{
    /* 区切りは / も \ も、続けて並んだもの（"\/" など）も一つとみなす */
    wchar_t buf[MAX_PATH];
    size_t n = 0, m = wcslen(suf), i;
    for (; *p && n < MAX_PATH - 1; p++) {
        wchar_t a = *p == L'/' ? L'\\' : towlower(*p);
        if (a == L'\\' && n && buf[n - 1] == L'\\') continue;
        buf[n++] = a;
    }
    if (n < m) return 0;
    for (i = 0; i < m; i++)
        if (buf[n - m + i] != suf[i]) return 0;
    return 1;
}

/* 読み替えの表: 元のパスの末尾 → nwnjp の中のファイル */
static const wchar_t *g_redirSuf[] = {L"\\lang\\en\\data\\dialog.tlk", L"\\data\\nwm\\repository.json",
                                      L"\\data\\mod\\repository.json", L"\\data\\tlk\\ossian.tlk",
                                      L"\\data\\tlk\\dla.tlk", L"\\data\\tlk\\tyrants.tlk"};
static const wchar_t *g_redirName[] = {L"dialog.tlk", L"repo_nwm.json", L"repo_mod.json", L"ossian.tlk",
                                       L"dla.tlk", L"tyrants.tlk"};
#define NREDIR (sizeof(g_redirName) / sizeof(g_redirName[0]))
static wchar_t g_redirPath[NREDIR][MAX_PATH];
static int g_redirOk[NREDIR];

static void init_redirect(void)
{
    int i;
    for (i = 0; i < (int)NREDIR; i++) {
        swprintf_s(g_redirPath[i], MAX_PATH, L"%s\\%s", g_dir, g_redirName[i]);
        g_redirOk[i] = GetFileAttributesW(g_redirPath[i]) != INVALID_FILE_ATTRIBUTES;
    }
}

static const wchar_t *redirect_of(const wchar_t *f)
{
    int i;
    for (i = 0; i < (int)NREDIR; i++)
        if (g_redirOk[i] && ends_w(f, g_redirSuf[i])) return g_redirPath[i];
    return NULL;
}

static HANDLE WINAPI my_CFW(LPCWSTR f, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD d, DWORD fl, HANDLE t)
{
#ifdef NWNJP_TEST
    if (f && wcsstr(f, L".json")) jlog("open (W) %S", f);
    if (f) { const wchar_t *q; for (q = f; *q; q++) if (*q >= 0x80) { char u[1024]; WideCharToMultiByte(CP_UTF8, 0, f, -1, u, 1024, NULL, NULL); jlog("CFW %s", u); break; } }
#endif
    if (f && !(a & GENERIC_WRITE)) {
        const wchar_t *r = redirect_of(f);
        if (r) {
            jlog("redirect (W) %S", r);
            return o_CFW(r, a, s, sa, d, fl, t);
        }
    }
    return o_CFW(f, a, s, sa, d, fl, t);
}

static int a2w(const char *s, wchar_t *w, int n);
static int has_high(const char *s);
static HANDLE WINAPI my_CFA(LPCSTR f, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD d, DWORD fl, HANDLE t)
{
#ifdef NWNJP_TEST
    if (f && strstr(f, ".json")) jlog("open (A) %s", f);
    if (f && has_high(f)) jlog("CFA %s", f);
#endif
    if (f && !(a & GENERIC_WRITE)) {
        wchar_t w[MAX_PATH];
        if (MultiByteToWideChar(CP_ACP, 0, f, -1, w, MAX_PATH)) {
            const wchar_t *r = redirect_of(w);
            if (r) {
                jlog("redirect (A) %S", r);
                return o_CFW(r, a, s, sa, d, fl, t);
            }
        }
    }
    if (f && has_high(f)) {
        wchar_t w[1024];
        if (a2w(f, w, 1024)) return o_CFW(w, a, s, sa, d, fl, t);
    }
    return o_CFA(f, a, s, sa, d, fl, t);
}

/* ---- 冒険に埋め込まれた英文の差し替え（CExoLocString::AddString） ---- */
static u8 *read_all(const wchar_t *path, DWORD *psz);
typedef struct { char *s; unsigned len; } ExoStr;
typedef int (*fnAddStr)(void *self, int lang, ExoStr *str, unsigned char gender);
typedef void *(*fnExoAssign)(ExoStr *self, const char *s);
static fnAddStr o_AddStr;
static fnExoAssign p_ExoAssign;
static char **g_embKey, **g_embVal;
static unsigned g_embCap;   /* 2 の累乗 */

static unsigned fnv(const char *s)
{
    unsigned h = 2166136261u;
    while (*s) h = (h ^ (u8)*s++) * 16777619u;
    return h;
}

static char *unesc_dup(const char *s, size_t n)
{
    char *o = (char *)malloc(n + 1), *q = o;
    size_t i;
    for (i = 0; i < n; i++) {
        if (s[i] == '\\' && i + 1 < n) {
            char c = s[++i];
            *q++ = c == 'n' ? '\n' : c == 't' ? '\t' : c == 'r' ? '\r' : c;
        } else
            *q++ = s[i];
    }
    *q = 0;
    return o;
}

/* 表の鍵は UTF-8 で書いてあるが、冒険の中の英語の文は cp1252（’ は 0x92 など）なので、
   非 ASCII の字を含む鍵は cp1252 に直した形も作って両方で引けるようにする。直せない字があれば NULL */
static char *key_cp1252(const char *k)
{
    const char *p;
    wchar_t *w;
    char *o;
    int wn, on;
    BOOL bad = FALSE;
    for (p = k; *p && !((u8)*p & 0x80); p++) ;
    if (!*p) return NULL;
    wn = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, k, -1, NULL, 0);
    if (wn <= 0) return NULL;
    w = (wchar_t *)malloc(wn * sizeof(wchar_t));
    MultiByteToWideChar(CP_UTF8, 0, k, -1, w, wn);
    on = WideCharToMultiByte(1252, WC_NO_BEST_FIT_CHARS, w, -1, NULL, 0, NULL, &bad);
    if (on <= 0 || bad) { free(w); return NULL; }
    o = (char *)malloc(on);
    WideCharToMultiByte(1252, WC_NO_BEST_FIT_CHARS, w, -1, o, on, NULL, &bad);
    free(w);
    if (bad) { free(o); return NULL; }
    return o;
}

static void emb_put(char *k, char *v, unsigned *n)
{
    unsigned h = fnv(k) & (g_embCap - 1);
    while (g_embKey[h] && strcmp(g_embKey[h], k)) h = (h + 1) & (g_embCap - 1);
    if (!g_embKey[h]) (*n)++;
    g_embKey[h] = k;
    g_embVal[h] = v;
}

static void load_emb(void)
{
    wchar_t fp[MAX_PATH];
    DWORD sz, i;
    u8 *d;
    unsigned n = 0;
    swprintf_s(fp, MAX_PATH, L"%s\\emb.tsv", g_dir);
    d = read_all(fp, &sz);
    if (!d) return;
    for (i = 0; i < sz; i++)
        if (d[i] == '\n') n++;
    g_embCap = 1;
    while (g_embCap < n * 3 + 16) g_embCap <<= 1;
    g_embKey = (char **)calloc(g_embCap, sizeof(char *));
    g_embVal = (char **)calloc(g_embCap, sizeof(char *));
    n = 0;
    for (i = 0; i < sz;) {
        DWORD e = i, tab = 0;
        while (e < sz && d[e] != '\n') {
            if (d[e] == '\t' && !tab) tab = e;
            e++;
        }
        if (tab) {
            DWORD ve = e;
            char *k, *v;
            if (ve > tab && d[ve - 1] == '\r') ve--;
            k = unesc_dup((char *)d + i, tab - i);
            v = unesc_dup((char *)d + tab + 1, ve - tab - 1);
            emb_put(k, v, &n);
            k = key_cp1252(k);
            if (k) emb_put(k, v, &n);
        }
        i = e + 1;
    }
    free(d);
    jlog("emb %u", n);
}

static const char *emb_lookup(const char *s)
{
    unsigned h;
    if (!g_embCap || !s || !*s) return NULL;
    h = fnv(s) & (g_embCap - 1);
    while (g_embKey[h]) {
        if (!strcmp(g_embKey[h], s)) return g_embVal[h];
        h = (h + 1) & (g_embCap - 1);
    }
    return NULL;
}

/* 台本の文字列（CVirtualMachine::StackPopString で受け取る引数）: 丸ごと一致、または先頭・末尾の一致 */
typedef struct { char **key, **val; unsigned cap; unsigned short lens[512]; int nlens; } StrMap;
static StrMap g_ncs;
typedef int (*fnPopStr)(void *vm, ExoStr *out);
static fnPopStr o_PopStr;

static unsigned fnv_n(const char *s, size_t n)
{
    unsigned h = 2166136261u;
    while (n--) h = (h ^ (u8)*s++) * 16777619u;
    return h;
}

static void map_load(StrMap *m, const wchar_t *name)
{
    wchar_t fp[MAX_PATH];
    DWORD sz, i;
    u8 *d;
    unsigned n = 0;
    swprintf_s(fp, MAX_PATH, L"%s\\%s", g_dir, name);
    d = read_all(fp, &sz);
    if (!d) return;
    for (i = 0; i < sz; i++)
        if (d[i] == '\n') n++;
    m->cap = 1;
    while (m->cap < n * 3 + 16) m->cap <<= 1;
    m->key = (char **)calloc(m->cap, sizeof(char *));
    m->val = (char **)calloc(m->cap, sizeof(char *));
    for (i = 0; i < sz;) {
        DWORD e = i, tab = 0;
        while (e < sz && d[e] != '\n') {
            if (d[e] == '\t' && !tab) tab = e;
            e++;
        }
        if (tab) {
            DWORD ve = e;
            char *k, *v, *k2;
            int pass;
            if (ve > tab && d[ve - 1] == '\r') ve--;
            k = unesc_dup((char *)d + i, tab - i);
            v = unesc_dup((char *)d + tab + 1, ve - tab - 1);
            k2 = key_cp1252(k);  /* cp1252 の形でも引けるように（load_emb と同じ） */
            for (pass = 0; pass < 2; pass++, k = k2) {
                unsigned h, L;
                int j, have = 0;
                if (!k) break;
                L = (unsigned)strlen(k);
                h = fnv_n(k, L) & (m->cap - 1);
                while (m->key[h] && strcmp(m->key[h], k)) h = (h + 1) & (m->cap - 1);
                m->key[h] = k;
                m->val[h] = v;
                for (j = 0; j < m->nlens; j++)
                    if (m->lens[j] == L) have = 1;
                if (!have && m->nlens < 512 && L < 65536) m->lens[m->nlens++] = (unsigned short)L;
            }
        }
        i = e + 1;
    }
    free(d);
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

/* 描くときだけ置き換える文（ui_text.tsv）。大文字で始まる短い文だけ引く */
static StrMap g_ui;
static const char *ui_lookup(const char *s, size_t n)
{
    if (!g_ui.cap || (u8)s[0] < 'A' || (u8)s[0] > 'Z') return NULL;
    return map_get(&g_ui, s, n);
}

static int my_PopStr(void *vm, ExoStr *out)
{
    int r = o_PopStr(vm, out);
    if (r && out && out->s && g_ncs.cap) {
        const char *s = out->s, *j, *pj = NULL, *sj = NULL;
        size_t n = strlen(s), pl = 0, sl = 0;
        int k;
        if (n < 2) return r;
        j = map_get(&g_ncs, s, n);
        if (j) {
            p_ExoAssign(out, j);
            return r;
        }
        if (!strchr(s, ' ')) return r;
        for (k = 0; k < g_ncs.nlens; k++) {
            size_t L = g_ncs.lens[k];
            const char *v;
            if (L >= n || L < 3) continue;
            if (L > pl && (v = map_get(&g_ncs, s, L))) {
                pj = v;
                pl = L;
            }
            if (L > sl && (v = map_get(&g_ncs, s + n - L, L))) {
                sj = v;
                sl = L;
            }
        }
        if (pl + sl > n) sl = 0;
        if (pj || sj) {
            size_t a = pj ? strlen(pj) : 0, b = sj ? strlen(sj) : 0;
            char *buf = (char *)malloc(a + b + n + 1);
            memcpy(buf, pj ? pj : s, pj ? a : 0);
            memcpy(buf + (pj ? a : 0), s + pl, n - pl - sl);
            memcpy(buf + (pj ? a : 0) + n - pl - sl, sj ? sj : "", b);
            buf[(pj ? a : 0) + n - pl - sl + b] = 0;
            p_ExoAssign(out, buf);
            free(buf);
        }
    }
    return r;
}

/* オプション画面などの Nuklear の文。設定の名前から自動で作られた英語の見出し（「Game Auto Pause On Focus Loss」など）を、
   描くときに ui_text.tsv の訳に置き換える。nk_widget_text と nk_draw_text（記号がないので番地と中身で確かめる）の頭を書き換える */
static void write_jump(BYTE *at, void *to);
static HMODULE g_exe;
#define RVA_NK_WIDGET_TEXT 0xa75460
#define RVA_NK_DRAW_TEXT   0xa81600
typedef void (*fnNkText)(void *a, void *rect, const char *str, int len, void *e, UINT64 f, UINT64 g);
static fnNkText o_NkWidgetText, o_NkDrawText;

static const char *nk_tr(const char *str, int *len)
{
    const char *j;
    if (!str || *len <= 0 || *len >= 96) return str;
#ifdef NWNJP_TEST
    drawn_log(str, *len);
#endif
    j = g_ui.cap ? map_get(&g_ui, str, (size_t)*len) : NULL;
    if (!j) return str;
    *len = (int)strlen(j);
    return j;
}

static void my_NkWidgetText(void *out, void *rect, const char *str, int len, void *t, UINT64 align, UINT64 font)
{
    if (!out) return;
    str = nk_tr(str, &len);
    o_NkWidgetText(out, rect, str, len, t, align, font);
}

static void my_NkDrawText(void *b, void *rect, const char *str, int len, void *font, UINT64 bg, UINT64 fg)
{
    if (!b) return;
    str = nk_tr(str, &len);
    o_NkDrawText(b, rect, str, len, font, bg, fg);
}

/* 頭の「test rcx,rcx / je ret」(9 バイト) は呼ぶ側で済ませ、続く 5 バイトを写して元へ戻る */
static void *nk_hook(BYTE *fn, const BYTE *sig, void *to)
{
    BYTE *t;
    if (memcmp(fn, sig, 14)) return NULL;
    t = (BYTE *)VirtualAlloc(NULL, 64, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!t) return NULL;
    memcpy(t, fn + 9, 5);
    t[5] = 0xFF;
    t[6] = 0x25;
    *(DWORD *)(t + 7) = 0;
    *(void **)(t + 11) = fn + 14;
    write_jump(fn, to);
    return t;
}

static void nk_install(void)
{
    static const BYTE sigW[14] = {0x48, 0x85, 0xc9, 0x0f, 0x84, 0x8d, 0x03, 0x00, 0x00, 0x48, 0x8b, 0xc4, 0x53, 0x55};
    static const BYTE sigD[14] = {0x48, 0x85, 0xc9, 0x0f, 0x84, 0xc2, 0x01, 0x00, 0x00, 0x4c, 0x8b, 0xdc, 0x55, 0x56};
    BYTE *b = (BYTE *)g_exe;
    if (!g_ui.cap || !b) return;
    o_NkWidgetText = (fnNkText)nk_hook(b + RVA_NK_WIDGET_TEXT, sigW, (void *)my_NkWidgetText);
    o_NkDrawText = (fnNkText)nk_hook(b + RVA_NK_DRAW_TEXT, sigD, (void *)my_NkDrawText);
    jlog("nuklear text %d %d", o_NkWidgetText != NULL, o_NkDrawText != NULL);
}

/* 冒険の名前（module.ifo の Mod_Name）はセーブのファイル名になるので訳さない。
   CResGFF::ReadFieldCExoLocString が Mod_Name を読んでいる間は AddString で置き換えない。
   冒険の名前と同じ英文（地名・日誌の項目名）の訳は emb_mn.tsv にあり、この見分けが効くときだけ使う */
static StrMap g_embMN;
static int g_rfHooked;
static __declspec(thread) int g_inModName;
typedef void *(*fnReadLoc)(void *self, void *ret, void *st, const char *label, int *ok, void *def);
static fnReadLoc o_ReadLoc;

static void *my_ReadLoc(void *self, void *ret, void *st, const char *label, int *ok, void *def)
{
    void *r;
    int old = g_inModName;
    g_inModName = label && !strcmp(label, "Mod_Name");
    r = o_ReadLoc(self, ret, st, label, ok, def);
    g_inModName = old;
    return r;
}

static int my_AddStr(void *self, int lang, ExoStr *str, unsigned char gender)
{
#ifdef NWNJP_TEST
    if (lang == 0 && str && str->s && g_embMN.cap && map_get(&g_embMN, str->s, strlen(str->s)))
        jlog("emb_mn %s: %s from %p", g_inModName ? "kept (Mod_Name)" : "translated", str->s,
             (void *)((BYTE *)_ReturnAddress() - (BYTE *)GetModuleHandleW(NULL)));
#endif
    if (lang == 0 && str && str->s && !g_inModName) {
        const char *j = emb_lookup(str->s);
        if (!j && g_rfHooked) j = map_get(&g_embMN, str->s, strlen(str->s));
        if (j) p_ExoAssign(str, j);
    }
    return o_AddStr(self, lang, str, gender);
}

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

/* ---- 書き換え ---- */
static void write_jump(BYTE *at, void *to)
{
    DWORD op;
    VirtualProtect(at, 14, PAGE_EXECUTE_READWRITE, &op);
    at[0] = 0xFF;
    at[1] = 0x25;
    *(DWORD *)(at + 2) = 0;
    *(void **)(at + 6) = to;
    VirtualProtect(at, 14, op, &op);
    FlushInstructionCache(GetCurrentProcess(), at, 14);
}

static void *make_tramp(BYTE *at, int steal)
{
    BYTE *t = (BYTE *)VirtualAlloc(NULL, 64, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!t) return NULL;
    memcpy(t, at, steal);
    t[steal] = 0xFF;
    t[steal + 1] = 0x25;
    *(DWORD *)(t + steal + 2) = 0;
    *(void **)(t + steal + 6) = at + steal;
    return t;
}

static HMODULE g_exe;
static void *ex(const char *name);

/* ---- 日本語のファイル名（UTF-8 のまま ANSI の関数に渡ってくるので広い文字に直す） ---- */
static int a2w(const char *s, wchar_t *w, int n)
{
    UINT cp = utf8_highvalid((const u8 *)s) ? CP_UTF8 : CP_ACP;
    return MultiByteToWideChar(cp, 0, s, -1, w, n);
}

static int has_high(const char *s)
{
    while (*s) if ((u8)*s++ >= 0x80) return 1;
    return 0;
}

#define WRAP1(name, T, call) \
    typedef T (WINAPI *fn##name)(LPCSTR); static fn##name o_##name; \
    static T WINAPI my_##name(LPCSTR a) { \
        wchar_t w[1024]; \
        if (a && has_high(a) && a2w(a, w, 1024)) return call; \
        return o_##name(a); }

WRAP1(DeleteFileA, BOOL, DeleteFileW(w))
WRAP1(RemoveDirectoryA, BOOL, RemoveDirectoryW(w))
WRAP1(GetFileAttributesA, DWORD, GetFileAttributesW(w))

typedef BOOL (WINAPI *fnCreateDirectoryA)(LPCSTR, LPSECURITY_ATTRIBUTES);
static fnCreateDirectoryA o_CreateDirectoryA;
static BOOL WINAPI my_CreateDirectoryA(LPCSTR a, LPSECURITY_ATTRIBUTES sa)
{
    wchar_t w[1024];
    if (a && has_high(a) && a2w(a, w, 1024)) return CreateDirectoryW(w, sa);
    return o_CreateDirectoryA(a, sa);
}

typedef BOOL (WINAPI *fnCopyFileA)(LPCSTR, LPCSTR, BOOL);
static fnCopyFileA o_CopyFileA;
static BOOL WINAPI my_CopyFileA(LPCSTR a, LPCSTR b, BOOL f)
{
    wchar_t w1[1024], w2[1024];
    if (a && b && (has_high(a) || has_high(b)) && a2w(a, w1, 1024) && a2w(b, w2, 1024))
        return CopyFileW(w1, w2, f);
    return o_CopyFileA(a, b, f);
}

typedef int (WINAPI *fnSHCDA)(HWND, LPCSTR, const SECURITY_ATTRIBUTES *);
static fnSHCDA o_SHCDA;
static int WINAPI my_SHCDA(HWND h, LPCSTR a, const SECURITY_ATTRIBUTES *sa)
{
    wchar_t w[1024];
    typedef int (WINAPI *fnSHCDW)(HWND, LPCWSTR, const SECURITY_ATTRIBUTES *);
    static fnSHCDW p;
    if (!p) p = (fnSHCDW)GetProcAddress(GetModuleHandleW(L"shell32.dll"), "SHCreateDirectoryExW");
    if (p && a && has_high(a) && a2w(a, w, 1024)) return p(h, w, sa);
    return o_SHCDA(h, a, sa);
}

/* 探した名前は UTF-8 で返す（ゲームは名前を UTF-8 として扱う） */
static void fd_w2a(const WIN32_FIND_DATAW *fw, WIN32_FIND_DATAA *fa)
{
    memcpy(fa, fw, offsetof(WIN32_FIND_DATAA, cFileName));
    if (!WideCharToMultiByte(CP_UTF8, 0, fw->cFileName, -1, fa->cFileName, MAX_PATH, NULL, NULL))
        WideCharToMultiByte(CP_ACP, 0, fw->cAlternateFileName, -1, fa->cFileName, MAX_PATH, NULL, NULL);
    WideCharToMultiByte(CP_ACP, 0, fw->cAlternateFileName, -1, fa->cAlternateFileName, 14, NULL, NULL);
}

static HANDLE WINAPI my_FindFirstFileA(LPCSTR a, LPWIN32_FIND_DATAA fa)
{
    wchar_t w[1024];
    WIN32_FIND_DATAW fw;
    HANDLE h;
    if (!a || !a2w(a, w, 1024)) return INVALID_HANDLE_VALUE;
    h = FindFirstFileW(w, &fw);
    if (h != INVALID_HANDLE_VALUE) fd_w2a(&fw, fa);
    return h;
}

static BOOL WINAPI my_FindNextFileA(HANDLE h, LPWIN32_FIND_DATAA fa)
{
    WIN32_FIND_DATAW fw;
    if (!FindNextFileW(h, &fw)) return FALSE;
    fd_w2a(&fw, fa);
    return TRUE;
}


/* 標準ライブラリなどが UTF-8 の名前を ANSI として広い文字に直すのを UTF-8 で直す */
typedef int (WINAPI *fnMB)(UINT, DWORD, LPCCH, int, LPWSTR, int);
static fnMB o_MB;
static UINT g_acp;

static int utf8_highvalid_n(const u8 *s, int n)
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
    if (s && (cp == CP_ACP || cp == CP_THREAD_ACP || cp == g_acp) && utf8_highvalid_n((const u8 *)s, n)) {
#ifdef NWNJP_TEST
        jlog("MB %u -> utf8: %.*s", cp, n < 0 ? 200 : (n > 200 ? 200 : n), s);
#endif
        cp = CP_UTF8;
        fl &= MB_ERR_INVALID_CHARS;
    }
#ifdef NWNJP_TEST
    else if (s && (cp == CP_ACP || cp == CP_THREAD_ACP || cp == g_acp)) {
        int i, k = 0, m = n < 0 ? (int)strlen(s) : n;
        char hx[700];
        for (i = 0; i < m && k < 680; i++) {
            u8 c = (u8)s[i];
            if (c >= 0x80) k += sprintf(hx + k, "<%02X>", c); else hx[k++] = c ? c : '0';
        }
        hx[k] = 0;
        if (strchr(hx, '<')) jlog("MB %u bad: %s", cp, hx);
    }
#endif
    return o_MB(cp, fl, s, n, w, wn);
}


/* CExoString::StripNonAlphaNumeric は英数字と西欧の文字だけ残すので、日本語は 1 バイトだけ残って
   開けない名前になる（モジュール名が日本語だとセーブで落ちる）。UTF-8 の文字はそのまま残す */
typedef struct { char *s; unsigned len; } ExoStrS;
typedef int (*fnStrip)(ExoStrS *, int, int, int);
static fnStrip o_Strip;

static int my_Strip(ExoStrS *e, int lower, int atdot, int intl)
{
    char allow[128];
    unsigned i, o = 0;
    int changed = 0;
    if (!e->s || !e->len || !utf8_highvalid_n((const u8 *)e->s, (int)e->len))
        return o_Strip(e, lower, atdot, intl);
    strcpy(allow, lower ? "abcdefghijklmnopqrstuvwxyz0123456789'_-"
                        : "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789");
    if (atdot) strcat(allow, "@.");
    if (intl) strcat(allow, ".',_- ");
    for (i = 0; i < e->len; i++) {
        unsigned char c = (unsigned char)e->s[i];
        if (c >= 0x80) { e->s[o++] = (char)c; continue; }
        if (lower && c >= 'A' && c <= 'Z') c += 0x20;
        if (c && strchr(allow, c) && !(o == 0 && (c == '.' || c == ' ')))
            e->s[o++] = (char)c;
        else
            changed = 1;
    }
    e->s[o] = 0;
    e->len = o;
    return changed;
}

static void install_fileio(void)
{
    void *dummy;
    BYTE *fn;
    g_acp = GetACP();
    patch_iat(g_exe, "KERNEL32.dll", "MultiByteToWideChar", (void *)my_MB, (void **)&o_MB);
    fn = (BYTE *)ex("?StripNonAlphaNumeric@CExoString@@QEAAHHHH@Z");
    if (fn && !memcmp(fn, "\x48\x89\x6C\x24\x18\x56\x57\x41\x56\x48\x81\xEC\xB0\x00\x00\x00", 16)) {
        o_Strip = (fnStrip)make_tramp(fn, 16);
        write_jump(fn, (void *)my_Strip);
    } else
        jlog("StripNonAlphaNumeric not patched");
    patch_iat(g_exe, "KERNEL32.dll", "DeleteFileA", (void *)my_DeleteFileA, (void **)&o_DeleteFileA);
    patch_iat(g_exe, "KERNEL32.dll", "RemoveDirectoryA", (void *)my_RemoveDirectoryA, (void **)&o_RemoveDirectoryA);
    patch_iat(g_exe, "KERNEL32.dll", "GetFileAttributesA", (void *)my_GetFileAttributesA, (void **)&o_GetFileAttributesA);
    patch_iat(g_exe, "KERNEL32.dll", "CreateDirectoryA", (void *)my_CreateDirectoryA, (void **)&o_CreateDirectoryA);
    patch_iat(g_exe, "KERNEL32.dll", "CopyFileA", (void *)my_CopyFileA, (void **)&o_CopyFileA);
    patch_iat(g_exe, "KERNEL32.dll", "FindFirstFileA", (void *)my_FindFirstFileA, &dummy);
    patch_iat(g_exe, "KERNEL32.dll", "FindNextFileA", (void *)my_FindNextFileA, &dummy);
    patch_iat(g_exe, "SHELL32.dll", "SHCreateDirectoryExA", (void *)my_SHCDA, (void **)&o_SHCDA);
}


/* ---- NUI（Nuklear）のフォントに日本語を足す ---- */
typedef void *(*fnNkAdd)(void *atlas, char *cfg);
static fnNkAdd o_NkAdd;
static void *g_jpTTF;
static size_t g_jpTTFSize;
static unsigned *g_nkRange;

static void *__fastcall my_NkAdd(void *atlas, char *cfg)
{
    /* 1 つ目（既定）のフォントだけ、TTF を日本語フォントに替える。merge_mode はこの版では落ちる */
    if (atlas && cfg && !cfg[0x19] && g_jpTTF && g_nkRange && *(int *)((char *)atlas + 0x188) == 0) {
        __declspec(align(16)) char c2[0x60];
        memcpy(c2, cfg, 0x58);
        *(void **)(c2 + 0x08) = g_jpTTF;
        *(size_t *)(c2 + 0x10) = g_jpTTFSize;
        c2[0x18] = 0;
        *(unsigned **)(c2 + 0x30) = g_nkRange;
        return o_NkAdd(atlas, c2);
    }
    return o_NkAdd(atlas, cfg);
}

static void setup_nuklear(void)
{
    BYTE *fn = (BYTE *)g_exe + 0xa824b0; /* nk_font_atlas_add（v89.8193.37-17） */
    static const BYTE pro[14] = {0x48, 0x89, 0x5c, 0x24, 0x18, 0x48, 0x89, 0x74, 0x24, 0x20, 0x41, 0x54, 0x41, 0x56};
    wchar_t fp[MAX_PATH];
    HANDLE h;
    DWORD rd;
    int i, k;
    if (IsBadReadPtr(fn, 14) || memcmp(fn, pro, 14) ||
        memcmp(fn + 0x14, "\x45\x33\xE4", 3)) {
        jlog("nuklear not patched");
        return;
    }
    swprintf_s(fp, MAX_PATH, L"%s\\BIZUDPGothic-Regular.ttf", g_dir);
    h = CreateFileW(fp, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) return;
    g_jpTTFSize = GetFileSize(h, NULL);
    g_jpTTF = malloc(g_jpTTFSize);
    if (!g_jpTTF || !ReadFile(h, g_jpTTF, (DWORD)g_jpTTFSize, &rd, NULL)) {
        CloseHandle(h);
        g_jpTTF = NULL;
        return;
    }
    CloseHandle(h);
    /* 足す字の範囲（連続する字はまとめる） */
    g_nkRange = (unsigned *)calloc((size_t)g_njp * 2 + 4, sizeof(unsigned));
    g_nkRange[0] = 0x20;
    g_nkRange[1] = 0xFF;
    k = 2;
    for (i = 0; i < g_njp; i++) {
        if (k > 2 && g_nkRange[k - 1] + 1 == g_jpcps[i])
            g_nkRange[k - 1] = g_jpcps[i];
        else {
            g_nkRange[k++] = g_jpcps[i];
            g_nkRange[k++] = g_jpcps[i];
        }
    }
    g_nkRange[k] = 0;
    o_NkAdd = (fnNkAdd)make_tramp(fn, 14);
    write_jump(fn, (void *)my_NkAdd);
    jlog("nuklear patched (%d ranges)", k / 2);
}

#ifdef NWNJP_TEST
/* ---- 試験用の入力（試験版で nwnjp\test.txt があるときだけ） ---- */
typedef int (*fnPush)(void *ev);
typedef void *(*fnGetWin)(void);
typedef unsigned (*fnWinID)(void *w);
typedef unsigned (*fnTicks)(void);
static fnPush p_Push;
static fnGetWin p_GetWin;
static fnWinID p_WinID;
static fnTicks p_Ticks;

static void push_mouse(unsigned type, int x, int y, int button)
{
    unsigned ev[14];
    void *w = p_GetWin();
    memset(ev, 0, sizeof ev);
    ev[0] = type;
    ev[1] = p_Ticks();
    ev[2] = w ? p_WinID(w) : 0;
    ev[3] = 0; /* which */
    if (type == 0x400) {
        ev[4] = 0;
        ((int *)ev)[5] = x;
        ((int *)ev)[6] = y;
    } else {
        unsigned char *b = (unsigned char *)&ev[4];
        b[0] = (unsigned char)button;
        b[1] = (type == 0x401) ? 1 : 0;
        b[2] = 1;
        ((int *)ev)[5] = x;
        ((int *)ev)[6] = y;
    }
    p_Push(ev);
}

static void push_key(unsigned type, int scancode, int sym)
{
    unsigned ev[14];
    void *w = p_GetWin();
    unsigned char *b;
    memset(ev, 0, sizeof ev);
    ev[0] = type;
    ev[1] = p_Ticks();
    ev[2] = w ? p_WinID(w) : 0;
    b = (unsigned char *)&ev[3];
    b[0] = (type == 0x300) ? 1 : 0;
    ((int *)ev)[4] = scancode;
    ((int *)ev)[5] = sym;
    p_Push(ev);
}

static void push_winev(int code)
{
    unsigned ev[14];
    void *w = p_GetWin();
    memset(ev, 0, sizeof ev);
    ev[0] = 0x200;
    ev[1] = p_Ticks();
    ev[2] = w ? p_WinID(w) : 0;
    ((unsigned char *)&ev[3])[0] = (unsigned char)code;
    p_Push(ev);
}

static DWORD WINAPI test_thread(LPVOID unused)
{
    wchar_t cf[MAX_PATH];
    (void)unused;
    swprintf_s(cf, MAX_PATH, L"%s\\cmd.txt", g_dir);
    for (;;) {
        FILE *f;
        char line[256];
        Sleep(100);
        f = _wfopen(cf, L"r");
        if (!f) continue;
        while (fgets(line, sizeof line, f)) {
            int x, y, a, b;
            if (!strncmp(line, "focus", 5)) {
                push_winev(10); /* ENTER */
                push_winev(12); /* FOCUS_GAINED */
            } else if (sscanf(line, "click %d %d", &x, &y) == 2 || sscanf(line, "rclick %d %d", &x, &y) == 2) {
                int btn = line[0] == 'r' ? 3 : 1;
                push_winev(10);
                push_winev(12);
                push_mouse(0x400, x, y, 0);
                Sleep(80);
                push_mouse(0x401, x, y, btn);
                Sleep(80);
                push_mouse(0x402, x, y, btn);
            } else if (sscanf(line, "move %d %d", &x, &y) == 2) {
                push_mouse(0x400, x, y, 0);
            } else if (sscanf(line, "key %d %d", &a, &b) == 2) {
                push_key(0x300, a, b);
                Sleep(60);
                push_key(0x301, a, b);
            } else if (!strncmp(line, "text ", 5)) {
                /* SDL_TEXTINPUT: type, timestamp, windowID, char text[32] */
                unsigned ev[14];
                void *w = p_GetWin();
                size_t n = strcspn(line + 5, "\r\n");
                memset(ev, 0, sizeof ev);
                ev[0] = 0x303;
                ev[1] = p_Ticks();
                ev[2] = w ? p_WinID(w) : 0;
                if (n > 31) n = 31;
                memcpy(&ev[3], line + 5, n);
                p_Push(ev);
            } else if (sscanf(line, "wait %d", &a) == 1) {
                Sleep(a);
            }
            Sleep(150);
        }
        fclose(f);
        _wremove(cf);
    }
}

static void start_test(void)
{
    wchar_t tf[MAX_PATH];
    swprintf_s(tf, MAX_PATH, L"%s\\test.txt", g_dir);
    if (GetFileAttributesW(tf) == INVALID_FILE_ATTRIBUTES) return;
    p_Push = (fnPush)ex("SDL_PushEvent");
    p_GetWin = (fnGetWin)ex("SDL_GL_GetCurrentWindow");
    p_WinID = (fnWinID)ex("SDL_GetWindowID");
    p_Ticks = (fnTicks)ex("SDL_GetTicks");
    if (p_Push && p_GetWin && p_WinID && p_Ticks) CreateThread(NULL, 0, test_thread, NULL, 0, NULL);
}
#endif

static void *ex(const char *name)
{
    void *p = (void *)GetProcAddress(g_exe, name);
    if (!p) jlog("missing: %s", name);
    return p;
}

static void *call_target(BYTE *at)
{
    if (at[0] != 0xE8) return NULL;
    return at + 5 + *(int *)(at + 1);
}

static u8 *read_all(const wchar_t *path, DWORD *psz)
{
    HANDLE h;
    DWORD sz, rd;
    u8 *d;
    h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) return NULL;
    sz = GetFileSize(h, NULL);
    d = (u8 *)malloc(sz + 4);
    if (!d || !ReadFile(h, d, sz, &rd, NULL)) {
        CloseHandle(h);
        free(d);
        return NULL;
    }
    CloseHandle(h);
    memset(d + sz, 0, 4);
    *psz = sz;
    return d;
}

static int load_charset(void)
{
    /* nwnjp の訳のファイルから U+0100 以上の字を集める＋かな・記号 */
    static u8 used[65536];
    static const wchar_t *files[] = {L"dialog.tlk", L"emb.tsv", L"repo_nwm.json", L"repo_mod.json", L"ncs.tsv",
                                     L"ossian.tlk", L"emb_mn.tsv", L"ui_text.tsv", L"dla.tlk", L"tyrants.tlk"};
    DWORD sz;
    u8 *d;
    unsigned i, k, f;
    if (!g_haveTlk) return 0;
    for (f = 0; f < sizeof(files) / sizeof(files[0]); f++) {
        wchar_t fp[MAX_PATH];
        swprintf_s(fp, MAX_PATH, L"%s\\%s", g_dir, files[f]);
        d = read_all(fp, &sz);
        if (!d) continue;
        for (i = 0; i < sz;) {
            int g;
            unsigned cp;
            int n = next_char(d, i, sz, &g, &cp);
            if (n > 1 && cp >= 0x100 && cp < 65536) used[cp] = 1;
            i += n;
        }
        free(d);
    }
    for (k = 0x3000; k <= 0x30FF; k++) used[k] = 1;
    for (k = 0xFF01; k <= 0xFF5E; k++) used[k] = 1;
    used[0x2026] = used[0x2015] = used[0x2014] = used[0x201C] = used[0x201D] = used[0x2018] = used[0x2019] = 1;
    used[0x25CB] = used[0x25CF] = used[0x2605] = used[0x2606] = used[0x2192] = used[0x2190] = 1;
    used[0xFFFD] = 0;
    k = 0;
    for (i = 0x100; i < 65536; i++)
        if (used[i]) k++;
    g_jpcps = (unsigned short *)malloc(sizeof(unsigned short) * k);
    k = 0;
    for (i = 0x100; i < 65536; i++)
        if (used[i]) g_jpcps[k++] = (unsigned short)i;
    g_njp = (int)k;
    return 1;
}

static void install(void)
{
    BYTE *tt, *gsc, *fn;
    wchar_t p[MAX_PATH];
    int ok = 1;

    g_exe = GetModuleHandleW(NULL);
    GetModuleFileNameW(g_exe, p, MAX_PATH);
    if (!wcsstr(_wcslwr(p), L"nwmain")) return;

    p_Load = (fnLoad)ex("?Load@CAuroraTTFTexture@@QEAAXMPEAHHMMMPEAUAurTTFData@@@Z");
    p_TTFCtor = (fnTTFCtor)ex("??0CAuroraTTFTexture@@QEAA@PEBD@Z");
    p_TTFDtor = (fnTTFDtor)ex("??1CAuroraTTFTexture@@UEAA@XZ");
    p_Enhance = (fnEnhance)ex("?EnhanceCharacter@CAuroraTTFTexture@@AEAAXPEBEIIIIMMMAEAE1@Z");
    p_Build = (fnBuild)ex("?BuildAndStore@CAurTexture@@QEAAXXZ");
    p_Color = (fnColor)ex("?SetColor4f@RenderInterface@@SAXMMMM@Z");
    p_GetToken = (fnGetToken)ex(
        "?GetVertexStreamDataObjectTokenByAttributes@VertexDataObjectManager@@SAPEAVVertexStreamDataObject@@III@Z");
    p_GetVData = (fnGetVData)ex("?GetVertexData@VertexStreamDataObject@@QEAAPEAEXZ");
    p_Commit = (fnCommit)ex("?CommitVertexData@VertexStreamDataObject@@QEAAXII@Z");
    p_Render = (fnRender)ex(
        "?RenderVertexStreamData@RenderInterface@@SAXPEAVVertexStreamDataObject@@W4AuroraPrimitiveTypes@Aurora@@II@Z");
    p_Align = (fnAlign)ex("?AlignGUIToPixel@CAurora@@SAXAEAM@Z");
    p_Markup = (fnMarkup)ex("?ProcessTextMarkup@CAurFont@@QEAAHPEBDPEAPEAV1@AEAVCStringColor@@@Z");
    p_Assign = (fnAssign)ex("?assign@?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@QEAAAEAV12@QEBD_K@Z");
    g_savedCol = (float *)ex("?g_cSavedCol@@3VCStringColor@@A");
    tt = (BYTE *)ex("?GetTTFTexture@CAuroraInterface@@SAXPEBDMPEAHHMMMPEAUAurTTFData@@@Z");
    gsc = (BYTE *)ex("?GetSymbolCoords@CAurFontInfo@@QEAAXHPEAVVector@@0@Z");

    if (!p_Load || !p_TTFCtor || !p_TTFDtor || !p_Enhance || !p_Build || !p_Color || !p_GetToken || !p_GetVData ||
        !p_Commit || !p_Render || !p_Align || !p_Markup || !p_Assign || !g_savedCol || !tt || !gsc)
        ok = 0;
    /* メモリの確保と解放は Load の中の呼び出しから引く */
    if (ok) {
        p_Alloc = (fnAlloc)call_target((BYTE *)p_Load + 0xd6);
        p_Free = (fnFree)call_target((BYTE *)p_Load + 0x3fd);
        if (!p_Alloc || !p_Free || *(BYTE *)p_Alloc != 0xE9 || *(BYTE *)p_Free != 0xE9) {
            jlog("alloc/free not found");
            ok = 0;
        }
    }
    if (!ok) {
        jlog("unsupported nwmain.exe; not patched");
        return;
    }

    /* 日本語フォント */
    {
        wchar_t fp[MAX_PATH];
        swprintf_s(fp, MAX_PATH, L"%s\\BIZUDPGothic-Regular.ttf", g_dir);
        if (AddFontResourceExW(fp, FR_PRIVATE, 0) > 0) s_fontOk = 1;
        else jlog("font load failed");
        s_dc = CreateCompatibleDC(NULL);
    }
    swprintf_s(g_tlkW, MAX_PATH, L"%s\\dialog.tlk", g_dir);
    g_haveTlk = GetFileAttributesW(g_tlkW) != INVALID_FILE_ATTRIBUTES;
    load_charset();
    jlog("tlk=%d glyphs=%d", g_haveTlk, g_njp);
    setup_nuklear();

    write_jump(tt, (void *)my_GetTTFTexture);
    write_jump(gsc, (void *)my_GetSymbolCoords);
    fn = (BYTE *)ex("?TextOut@CAurFont@@QEAAHPEBDH@Z");
    if (fn) write_jump(fn, (void *)my_TextOut);
    fn = (BYTE *)ex("?CalculateVisibleStringLengthAndWidth@CAurFont@@QEAA_NPEAVCStringItem@@M_N@Z");
    if (fn) write_jump(fn, (void *)my_CalcVisible);
    fn = (BYTE *)ex("?UpdateCaret@CAurFont@@QEAAXPEAVCCaret@@PEBDM_N@Z");
    if (fn) write_jump(fn, (void *)my_UpdateCaret);

    fn = (BYTE *)ex("?ToUTF8@Encoding@@YA?AV?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@PEBDW4Locale@1@@Z");
    if (fn && !memcmp(fn, "\x40\x55\x56\x57\x41\x54\x41\x56\x48\x8B\xEC\x48\x83\xEC\x60", 15)) {
        o_ToUTF8 = (fnStrConv)make_tramp(fn, 15);
        write_jump(fn, (void *)my_ToUTF8);
    } else
        jlog("ToUTF8 not patched");
    fn = (BYTE *)ex("?FromUTF8@Encoding@@YA?AV?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@PEBDW4Locale@1@@Z");
    if (fn && !memcmp(fn, "\x48\x8B\xC4\x55\x57\x41\x54\x41\x55\x41\x56\x48\x8B\xEC", 14)) {
        o_FromUTF8 = (fnStrConv)make_tramp(fn, 14);
        write_jump(fn, (void *)my_FromUTF8);
    } else
        jlog("FromUTF8 not patched");

    load_emb();
    fn = (BYTE *)ex("?AddString@CExoLocString@@QEAAHHVCExoString@@E@Z");
    p_ExoAssign = (fnExoAssign)ex("??4CExoString@@QEAAAEAV0@PEBD@Z");
    if (g_embCap && fn && p_ExoAssign &&
        !memcmp(fn, "\x4C\x89\x44\x24\x18\x55\x56\x57\x48\x83\xEC\x40\x48\xC7\x44\x24\x20\xFE\xFF\xFF\xFF", 21)) {
        o_AddStr = (fnAddStr)make_tramp(fn, 21);
        write_jump(fn, (void *)my_AddStr);
    } else if (g_embCap)
        jlog("AddString not patched");
    fn = (BYTE *)ex("?ReadFieldCExoLocString@CResGFF@@QEAA?AVCExoLocString@@PEAVCResStruct@@PEBDAEAHAEBV2@@Z");
    if (o_AddStr && fn && !memcmp(fn, "\x48\x8B\xC4\x56\x57\x41\x54\x41\x56\x41\x57\x48\x83\xEC\x50", 15)) {
        o_ReadLoc = (fnReadLoc)make_tramp(fn, 15);
        write_jump(fn, (void *)my_ReadLoc);
        g_rfHooked = 1;
        map_load(&g_embMN, L"emb_mn.tsv");
        jlog("emb_mn %u", g_embMN.cap);
    } else
        jlog("ReadFieldCExoLocString not patched");

    map_load(&g_ui, L"ui_text.tsv");
    nk_install();
    map_load(&g_ncs, L"ncs.tsv");
    fn = (BYTE *)ex("?StackPopString@CVirtualMachine@@QEAAHPEAVCExoString@@@Z");
    if (g_ncs.cap && fn && p_ExoAssign &&
        !memcmp(fn, "\x48\x89\x5C\x24\x08\x48\x89\x74\x24\x10\x48\x89\x7C\x24\x18", 15)) {
        o_PopStr = (fnPopStr)make_tramp(fn, 15);
        write_jump(fn, (void *)my_PopStr);
    } else if (g_ncs.cap)
        jlog("StackPopString not patched");

    install_fileio();
    init_redirect();
    patch_iat(g_exe, "KERNEL32.dll", "CreateFileW", (void *)my_CFW, (void **)&o_CFW);
    patch_iat(g_exe, "KERNEL32.dll", "CreateFileA", (void *)my_CFA, (void **)&o_CFA);
    if (!o_CFW) o_CFW = CreateFileW;
    if (!o_CFA) o_CFA = CreateFileA;
#ifdef NWNJP_TEST
    start_test();
#endif
    jlog("installed");
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID res)
{
    if (r == DLL_PROCESS_ATTACH) {
        wchar_t lp[MAX_PATH], *q;
        DisableThreadLibraryCalls(h);
        load_real_version();
        GetModuleFileNameW(h, g_dir, MAX_PATH);
        q = wcsrchr(g_dir, L'\\');
        if (q) *q = 0;
        wcscat_s(g_dir, MAX_PATH, L"\\nwnjp");
        if (GetFileAttributesW(g_dir) == INVALID_FILE_ATTRIBUTES) return TRUE; /* 素の version.dll として働く */
#ifdef NWNJP_TEST
        swprintf_s(lp, MAX_PATH, L"%s\\nwnjp.log", g_dir);
        g_log = _wfopen(lp, L"w");
#else
        /* 配布版は nwnjp\debug.txt があるときだけ記録を書く */
        swprintf_s(lp, MAX_PATH, L"%s\\debug.txt", g_dir);
        if (GetFileAttributesW(lp) != INVALID_FILE_ATTRIBUTES) {
            swprintf_s(lp, MAX_PATH, L"%s\\nwnjp.log", g_dir);
            g_log = _wfopen(lp, L"w");
        }
#endif
        install();
    }
    (void)res;
    return TRUE;
}

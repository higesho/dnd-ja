/* 自動生成: glu32.dll の関数をシステムの glu32.dll へ渡す */
#include <windows.h>
static FARPROC g_glu[52];
static const char *g_gluNames[52] = {"gluBeginCurve", "gluBeginPolygon", "gluBeginSurface", "gluBeginTrim", "gluBuild1DMipmaps", "gluBuild2DMipmaps", "gluCylinder", "gluDeleteNurbsRenderer", "gluDeleteQuadric", "gluDeleteTess", "gluDisk", "gluEndCurve", "gluEndPolygon", "gluEndSurface", "gluEndTrim", "gluErrorString", "gluErrorUnicodeStringEXT", "gluGetNurbsProperty", "gluGetString", "gluGetTessProperty", "gluLoadSamplingMatrices", "gluLookAt", "gluNewNurbsRenderer", "gluNewQuadric", "gluNewTess", "gluNextContour", "gluNurbsCallback", "gluNurbsCurve", "gluNurbsProperty", "gluNurbsSurface", "gluOrtho2D", "gluPartialDisk", "gluPerspective", "gluPickMatrix", "gluProject", "gluPwlCurve", "gluQuadricCallback", "gluQuadricDrawStyle", "gluQuadricNormals", "gluQuadricOrientation", "gluQuadricTexture", "gluScaleImage", "gluSphere", "gluTessBeginContour", "gluTessBeginPolygon", "gluTessCallback", "gluTessEndContour", "gluTessEndPolygon", "gluTessNormal", "gluTessProperty", "gluTessVertex", "gluUnProject"};
void glu_init(void)
{
    char p[MAX_PATH]; HMODULE h; int i;
    GetSystemDirectoryA(p, MAX_PATH); lstrcatA(p, "\\glu32.dll");
    h = LoadLibraryA(p);
    for (i = 0; i < 52; i++) g_glu[i] = h ? GetProcAddress(h, g_gluNames[i]) : 0;
}
__declspec(naked) void x_gluBeginCurve(void) { __asm jmp dword ptr [g_glu + 0] }
__declspec(naked) void x_gluBeginPolygon(void) { __asm jmp dword ptr [g_glu + 4] }
__declspec(naked) void x_gluBeginSurface(void) { __asm jmp dword ptr [g_glu + 8] }
__declspec(naked) void x_gluBeginTrim(void) { __asm jmp dword ptr [g_glu + 12] }
__declspec(naked) void x_gluBuild1DMipmaps(void) { __asm jmp dword ptr [g_glu + 16] }
__declspec(naked) void x_gluBuild2DMipmaps(void) { __asm jmp dword ptr [g_glu + 20] }
__declspec(naked) void x_gluCylinder(void) { __asm jmp dword ptr [g_glu + 24] }
__declspec(naked) void x_gluDeleteNurbsRenderer(void) { __asm jmp dword ptr [g_glu + 28] }
__declspec(naked) void x_gluDeleteQuadric(void) { __asm jmp dword ptr [g_glu + 32] }
__declspec(naked) void x_gluDeleteTess(void) { __asm jmp dword ptr [g_glu + 36] }
__declspec(naked) void x_gluDisk(void) { __asm jmp dword ptr [g_glu + 40] }
__declspec(naked) void x_gluEndCurve(void) { __asm jmp dword ptr [g_glu + 44] }
__declspec(naked) void x_gluEndPolygon(void) { __asm jmp dword ptr [g_glu + 48] }
__declspec(naked) void x_gluEndSurface(void) { __asm jmp dword ptr [g_glu + 52] }
__declspec(naked) void x_gluEndTrim(void) { __asm jmp dword ptr [g_glu + 56] }
__declspec(naked) void x_gluErrorString(void) { __asm jmp dword ptr [g_glu + 60] }
__declspec(naked) void x_gluErrorUnicodeStringEXT(void) { __asm jmp dword ptr [g_glu + 64] }
__declspec(naked) void x_gluGetNurbsProperty(void) { __asm jmp dword ptr [g_glu + 68] }
__declspec(naked) void x_gluGetString(void) { __asm jmp dword ptr [g_glu + 72] }
__declspec(naked) void x_gluGetTessProperty(void) { __asm jmp dword ptr [g_glu + 76] }
__declspec(naked) void x_gluLoadSamplingMatrices(void) { __asm jmp dword ptr [g_glu + 80] }
__declspec(naked) void x_gluLookAt(void) { __asm jmp dword ptr [g_glu + 84] }
__declspec(naked) void x_gluNewNurbsRenderer(void) { __asm jmp dword ptr [g_glu + 88] }
__declspec(naked) void x_gluNewQuadric(void) { __asm jmp dword ptr [g_glu + 92] }
__declspec(naked) void x_gluNewTess(void) { __asm jmp dword ptr [g_glu + 96] }
__declspec(naked) void x_gluNextContour(void) { __asm jmp dword ptr [g_glu + 100] }
__declspec(naked) void x_gluNurbsCallback(void) { __asm jmp dword ptr [g_glu + 104] }
__declspec(naked) void x_gluNurbsCurve(void) { __asm jmp dword ptr [g_glu + 108] }
__declspec(naked) void x_gluNurbsProperty(void) { __asm jmp dword ptr [g_glu + 112] }
__declspec(naked) void x_gluNurbsSurface(void) { __asm jmp dword ptr [g_glu + 116] }
__declspec(naked) void x_gluOrtho2D(void) { __asm jmp dword ptr [g_glu + 120] }
__declspec(naked) void x_gluPartialDisk(void) { __asm jmp dword ptr [g_glu + 124] }
__declspec(naked) void x_gluPerspective(void) { __asm jmp dword ptr [g_glu + 128] }
__declspec(naked) void x_gluPickMatrix(void) { __asm jmp dword ptr [g_glu + 132] }
__declspec(naked) void x_gluProject(void) { __asm jmp dword ptr [g_glu + 136] }
__declspec(naked) void x_gluPwlCurve(void) { __asm jmp dword ptr [g_glu + 140] }
__declspec(naked) void x_gluQuadricCallback(void) { __asm jmp dword ptr [g_glu + 144] }
__declspec(naked) void x_gluQuadricDrawStyle(void) { __asm jmp dword ptr [g_glu + 148] }
__declspec(naked) void x_gluQuadricNormals(void) { __asm jmp dword ptr [g_glu + 152] }
__declspec(naked) void x_gluQuadricOrientation(void) { __asm jmp dword ptr [g_glu + 156] }
__declspec(naked) void x_gluQuadricTexture(void) { __asm jmp dword ptr [g_glu + 160] }
__declspec(naked) void x_gluScaleImage(void) { __asm jmp dword ptr [g_glu + 164] }
__declspec(naked) void x_gluSphere(void) { __asm jmp dword ptr [g_glu + 168] }
__declspec(naked) void x_gluTessBeginContour(void) { __asm jmp dword ptr [g_glu + 172] }
__declspec(naked) void x_gluTessBeginPolygon(void) { __asm jmp dword ptr [g_glu + 176] }
__declspec(naked) void x_gluTessCallback(void) { __asm jmp dword ptr [g_glu + 180] }
__declspec(naked) void x_gluTessEndContour(void) { __asm jmp dword ptr [g_glu + 184] }
__declspec(naked) void x_gluTessEndPolygon(void) { __asm jmp dword ptr [g_glu + 188] }
__declspec(naked) void x_gluTessNormal(void) { __asm jmp dword ptr [g_glu + 192] }
__declspec(naked) void x_gluTessProperty(void) { __asm jmp dword ptr [g_glu + 196] }
__declspec(naked) void x_gluTessVertex(void) { __asm jmp dword ptr [g_glu + 200] }
__declspec(naked) void x_gluUnProject(void) { __asm jmp dword ptr [g_glu + 204] }

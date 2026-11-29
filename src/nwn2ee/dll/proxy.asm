; version.dll の関数を本物の version.dll へ渡す
EXTERN g_ver:QWORD

.code
FWD MACRO name, idx
PUBLIC name
name PROC
    jmp qword ptr [g_ver + idx*8]
name ENDP
ENDM

FWD p_GetFileVersionInfoA, 0
FWD p_GetFileVersionInfoByHandle, 1
FWD p_GetFileVersionInfoExA, 2
FWD p_GetFileVersionInfoExW, 3
FWD p_GetFileVersionInfoSizeA, 4
FWD p_GetFileVersionInfoSizeExA, 5
FWD p_GetFileVersionInfoSizeExW, 6
FWD p_GetFileVersionInfoSizeW, 7
FWD p_GetFileVersionInfoW, 8
FWD p_VerFindFileA, 9
FWD p_VerFindFileW, 10
FWD p_VerInstallFileA, 11
FWD p_VerInstallFileW, 12
FWD p_VerLanguageNameA, 13
FWD p_VerLanguageNameW, 14
FWD p_VerQueryValueA, 15
FWD p_VerQueryValueW, 16
END

Unicode true
!include "MUI2.nsh"

!define APPNAME "Pandacode PDF Converter"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PandacodePDFConverter"

Name "${APPNAME}"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\${APPNAME}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUninstDetails show

!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\Pandacode PDF Converter.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir Pandacode PDF Converter"
!define MUI_FINISHPAGE_RUN_NOTCHECKED
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Spanish"

Function .onInit
  SetShellVarContext current
  SetRegView 64
  ; Use a dedicated per-user location; none of the user's document folders.
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\${APPNAME}"
  IfFileExists "$INSTDIR\*.*" 0 ready
  IfFileExists "$INSTDIR\Desinstalar.exe" ready
  MessageBox MB_ICONSTOP "Ya existe una carpeta con este nombre que no pertenece a una instalación reconocida. No se modificará." /SD IDOK
  SetErrorLevel 1
  Abort
  ready:
FunctionEnd

Section "Programa completo"
  SetShellVarContext current
  SetRegView 64
  SetOutPath "$INSTDIR"
  File /r "${BUNDLE}\*.*"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateDirectory "$SMPROGRAMS\${APPNAME}"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" "$INSTDIR\Pandacode PDF Converter.exe"
  CreateShortcut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\Pandacode PDF Converter.exe"
  WriteRegStr HKCU "${APPKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${APPKEY}" "Publisher" "Pandacode"
  WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${APPKEY}" "DisplayIcon" "$INSTDIR\Pandacode PDF Converter.exe"
  WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "${APPKEY}" "QuietUninstallString" '"$INSTDIR\Desinstalar.exe" /S'
  WriteRegDWORD HKCU "${APPKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${APPKEY}" "NoRepair" 1
SectionEnd

Function un.onInit
  SetShellVarContext current
  SetRegView 64
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\${APPNAME}" ready
  MessageBox MB_ICONSTOP "Ruta de instalación no reconocida. No se eliminará ningún archivo." /SD IDOK
  SetErrorLevel 1
  Abort
  ready:
FunctionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  Delete "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk"
  RMDir "$SMPROGRAMS\${APPNAME}"
  Delete "$DESKTOP\${APPNAME}.lnk"
  Delete "$INSTDIR\Pandacode PDF Converter.exe"
  Delete "$INSTDIR\LEEME-PORTABLE.txt"
  Delete "$INSTDIR\TERCEROS.txt"
  RMDir /r "$INSTDIR\LibreOffice"
  RMDir /r "$INSTDIR\Licencias"
  Delete "$INSTDIR\Desinstalar.exe"
  ; Only remove the app directory if empty: preserve unrelated user files.
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${APPKEY}"
SectionEnd

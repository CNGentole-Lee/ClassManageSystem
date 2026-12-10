; Inno Setup 6 script for ClassManageSystem (Windows installer).
;
; Build:
;   iscc packaging\windows\installer.iss /DMyAppVersion=3.0.0
;
; Expects PyInstaller output at dist\ClassManageSystem\ (onedir build).
;
; Design notes:
;   * per-user install (PrivilegesRequired=lowest): no admin rights needed,
;     which matters on school machines. Installs under %LOCALAPPDATA%\Programs.
;   * Qt DLLs stay as separate files inside the install directory, so users can
;     replace them (LGPL v3 section 4(d)).
;   * the LICENSE page is shown before installation (Apache-2.0 requires
;     shipping the license text; NOTICE and THIRD-PARTY-NOTICES are installed
;     next to the app).

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

; 仓库根目录由调用方以绝对路径传入：
;   ISCC.exe /DRepoRoot=D:\path\to\repo packaging\windows\installer.iss
; 不能用 "..\.." 推导 —— Inno 不会规范化，通配符会匹配失败
; （CI 实测：No files found matching "...\packaging\windows\\..\\..\\dist\...\*"）。
#ifndef RepoRoot
  #error RepoRoot is required. Pass /DRepoRoot=<absolute path to the repo root>.
#endif

#define MyAppName "ClassManageSystem"
#define MyAppDisplayName "Class Management Terminal"
#define MyAppPublisher "Gentole Lee"
#define MyAppExeName "ClassManageSystem.exe"
#define MyAppId "{{8F2A5C1E-7B34-4D9A-9E61-2C7B4F0A6D15}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppDisplayName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppDisplayName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppDisplayName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#RepoRoot}\dist
OutputBaseFilename=ClassManageSystem-{#MyAppVersion}-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; 安装包的版本元数据也要显式绑定 /DMyAppVersion，避免 Inno 从主 EXE 的
; 内嵌资源推断出旧版本（V4.1.0 事故里主 EXE 就是旧的 4.0.0）。
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductVersion={#MyAppVersion}.0
VersionInfoTextVersion={#MyAppVersion}
SetupIconFile={#SourcePath}\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
LicenseFile={#RepoRoot}\LICENSE
; The app itself writes data next to the executable; installing under
; %LOCALAPPDATA% keeps that directory writable for the current user.
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
; 更新时先请老师关闭正在运行的程序，否则 Windows 锁住 exe/dll，
; Inno 会跳过这些文件，装完还是旧运行时。
CloseApplications=yes
CloseApplicationsFilter=*.exe,*.dll
RestartApplications=no

; Inno 只会覆盖“新版里有”的文件，**不会删除旧版残留**。
; 同版本小更新时，旧的 _internal 里可能只有 cmd_native.exe，
; 新版程序找不到 cmd_sign.exe 就报“原生模块缺失”。
; 这里先把整个运行时删掉再铺新版 —— 保证全量替换。
; 只删程序自己的运行时目录；Data/、config.dat 等数据一律不动。
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\native"
; 主 EXE 也必须纳入全量替换：旧进程若仍锁着它，Inno 会跳过覆盖，
; 结果 _internal 是新版、主 EXE 还是旧版（版本号/资源对不上）。
Type: files; Name: "{app}\{#MyAppExeName}"

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "{#RepoRoot}\dist\ClassManageSystem\*"; DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#RepoRoot}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#RepoRoot}\NOTICE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#RepoRoot}\THIRD-PARTY-NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppDisplayName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppDisplayName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppDisplayName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; \
    Description: "{cm:LaunchProgram,{#MyAppDisplayName}}"; \
    Flags: nowait postinstall skipifsilent

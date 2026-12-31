; Installer for the current Windows user, signed unless windows.ps1 -Unsigned asked for a rehearsal. No PATH/registry changes or
; project deletion. Inno will invoke the same signer on Setup and Uninstall.
[Setup]
AppId=org.sprout.Studio
AppName=Sprout Studio
AppVersion={#SproutVersion}
DefaultDirName={localappdata}\Programs\Sprout Studio
DefaultGroupName=Sprout Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Output}
#ifdef Unsigned
OutputBaseFilename=sprout-studio-{#SproutVersion}-windows-x64-unsigned
#else
OutputBaseFilename=sprout-studio-{#SproutVersion}-windows-x64
SignTool=sproutpublisher
SignedUninstaller=yes
#endif
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\bin\sprout-studio.exe
DisableProgramGroupPage=yes
#ifdef DxcTerms
LicenseFile={#Payload}\programs\LICENSE-MS.txt
#endif

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Sprout Studio"; Filename: "{app}\bin\sprout-studio.exe"
Name: "{group}\Set up native game-code tools"; Filename: "{app}\bin\sprout.exe"; Parameters: "--setup-native-tools"

[Run]
Filename: "{app}\bin\sprout.exe"; Parameters: "--setup-native-tools"; Description: "Review installation of Microsoft C++ build tools and Windows SDK (requires Internet; may use several GB)"; Flags: postinstall unchecked skipifsilent

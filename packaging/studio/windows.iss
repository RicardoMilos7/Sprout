; Signed installer for the current Windows user. No PATH/registry changes or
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
OutputBaseFilename=sprout-studio-{#SproutVersion}-windows-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\bin\sprout-studio.exe
SignTool=sproutpublisher
SignedUninstaller=yes
DisableProgramGroupPage=yes

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Sprout Studio"; Filename: "{app}\bin\sprout-studio.exe"
Name: "{group}\Set up native game-code tools"; Filename: "{app}\bin\sprout.exe"; Parameters: "--setup-native-tools"

[Run]
Filename: "{app}\bin\sprout.exe"; Parameters: "--setup-native-tools"; Description: "Review installation of Microsoft C++ build tools and Windows SDK (requires Internet; may use several GB)"; Flags: postinstall unchecked skipifsilent

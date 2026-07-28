; Flora Agent for Windows — Inno Setup Installer
; Compile with Inno Setup 6+ (https://jrsoftware.org/isinfo.php)
; Run build.bat first to optionally compile the .exe, or this .iss
; works standalone using the .py + bundled Python.

#define MyAppName "Flora Agent"
#define MyAppShortName "FloraAgent"
#define MyAppVersion "1.0.0"
#ifndef IncludeExe
  #define IncludeExe ""
#endif
#define MyAppPublisher "FraudSense Zambia"
#define MyAppURL "https://fraudsense.zm"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/support
AppUpdatesURL={#MyAppURL}/downloads
DefaultDirName={autopf}\{#MyAppShortName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=.\dist
OutputBaseFilename=FloraAgent-Setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
DisableProgramGroupPage=yes
CloseApplications=no
UninstallDisplayIcon={app}\flora.ico
UninstallDisplayName={#MyAppName} {#MyAppVersion}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Types]
Name: "full"; Description: "Full installation"
Name: "custom"; Description: "Custom installation"; Flags: iscustom

[Components]
Name: "agent"; Description: "Flora Agent core files"; Types: full custom; Flags: fixed
Name: "service"; Description: "Install as Windows Service (auto-start)"; Types: full
Name: "shortcuts"; Description: "Start Menu shortcuts"; Types: full

[Files]
; Agent runner script (always included)
Source: "src\flora-agent-runner.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "src\flora_agent\*"; DestDir: "{app}\flora_agent"; Flags: ignoreversion recursesubdirs createallsubdirs

; Compiled .exe (only when building via build.bat with /dIncludeExe)
#if IncludeExe != ""
Source: "{#IncludeExe}"; DestDir: "{app}\flora-agent-runner.exe"; Flags: ignoreversion
#endif

; Embedded Python 3.12 portable
Source: "python-3.12.3-embed-amd64\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs

; Config template
Source: "src\config.template.json"; DestDir: "{app}"; Flags: ignoreversion

; Icons + branding
Source: "src\flora.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "src\fraudsense-logo.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "src\flora-logo.png"; DestDir: "{app}"; Flags: ignoreversion

[Dir]
Name: "{app}\data"; Permissions: users-full
Name: "{app}\logs"; Permissions: users-full
Name: "{app}\config"; Permissions: users-full

[InstallDelete]
Type: filesandordirs; Name: "{app}\data\*"
Type: filesandordirs; Name: "{app}\logs\*"

[Run]
Filename: "{app}\python\python.exe"; Parameters: """{app}\flora-agent-runner.py"" --install --token=""{code:GetEnrollmentToken}"" --api=""{code:GetApiBaseUrl}"""; WorkingDir: "{app}"; Flags: runhidden; StatusMsg: "Registering agent with FraudSense Flora..."; Check: EnrollmentTokenEntered

[UninstallRun]
Filename: "{app}\python\python.exe"; Parameters: """{app}\flora-agent-runner.py"" --uninstall"; WorkingDir: "{app}"; Flags: runhidden

[Icons]
Name: "{group}\{#MyAppName} Dashboard"; Filename: "{app}\python\python.exe"; Parameters: """{app}\flora-agent-runner.py"" --dashboard"; IconFilename: "{app}\flora.ico"
Name: "{group}\{#MyAppName} Service (restart)"; Filename: "{app}\python\python.exe"; Parameters: """{app}\flora-agent-runner.py"" --restart-service"; IconFilename: "{app}\flora.ico"
Name: "{group}\{#MyAppName} Logs"; Filename: "{app}\logs"; IconFilename: "{app}\flora.ico"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"; IconFilename: "{app}\flora.ico"
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\python\python.exe"; Parameters: """{app}\flora-agent-runner.py"""; WorkingDir: "{app}"; IconFilename: "{app}\flora.ico"

[CustomMessages]
EnrollmentTokenPageTitle=Enrollment Token
EnrollmentTokenPageDescription=Enter the Flora enrollment token from your FraudSense dashboard.
EnrollmentTokenLabel=&Enrollment token:
ApiBaseUrlLabel=&API base URL (optional):

[Code]
var
  EnrollmentTokenPage: TInputQueryWizardPage;

procedure InitializeWizard;
begin
  EnrollmentTokenPage := CreateInputQueryPage(
    wpSelectComponents,
    ExpandConstant('{cm:EnrollmentTokenPageTitle}'),
    ExpandConstant('{cm:EnrollmentTokenPageDescription}'),
    'Get your enrollment token from the Flora dashboard under "Enrollment Studio".' + #13#10 +
    'Leave blank to configure manually after installation.'
  );

  EnrollmentTokenPage.Add(ExpandConstant('{cm:EnrollmentTokenLabel}'), False);
  EnrollmentTokenPage.Add(ExpandConstant('{cm:ApiBaseUrlLabel}'), False);

  EnrollmentTokenPage.Values[0] := '';
  EnrollmentTokenPage.Values[1] := 'http://localhost:8001/api/v1';
end;

function GetEnrollmentToken(Param: String): String;
begin
  Result := EnrollmentTokenPage.Values[0];
end;

function GetApiBaseUrl(Param: String): String;
begin
  if EnrollmentTokenPage.Values[1] = '' then
    Result := 'http://localhost:8001/api/v1'
  else
    Result := EnrollmentTokenPage.Values[1];
end;

function EnrollmentTokenEntered: Boolean;
begin
  Result := EnrollmentTokenPage.Values[0] <> '';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    CreateDir(ExpandConstant('{app}\data'));
    CreateDir(ExpandConstant('{app}\logs'));
    CreateDir(ExpandConstant('{app}\config'));
  end;
end;

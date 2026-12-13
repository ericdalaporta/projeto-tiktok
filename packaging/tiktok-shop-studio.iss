; Instalador do TikTok Shop Studio (Inno Setup 6). Depois do PyInstaller, na raiz do repositório:
;   ISCC.exe /DVersion=1.0.0 packaging\tiktok-shop-studio.iss
; Instala só para o usuário (sem administrador), separado do Open Higgsfield, cria o atalho na área de trabalho e
; instala o WebView2 (a janela do app) se o Windows ainda não tiver.
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{6B0F5E2A-3C1D-4E7A-9F21-7A54C2B8D913}
AppName=TikTok Shop Studio
AppVersion={#Version}
AppPublisher=TikTok Shop Studio
DefaultDirName={localappdata}\Programs\TikTok Shop Studio
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=tiktok-shop-studio.ico
UninstallDisplayIcon={app}\TikTok Shop Studio.exe
UninstallDisplayName=TikTok Shop Studio
OutputDir=..
OutputBaseFilename=TikTok-Shop-Studio-instalador
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
WizardStyle=modern

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar ícone na área de trabalho"

[Files]
Source: "..\dist\TikTok Shop Studio\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall skipifsourcedoesntexist; Check: PrecisaWebView2

[Icons]
Name: "{autoprograms}\TikTok Shop Studio"; Filename: "{app}\TikTok Shop Studio.exe"
Name: "{autodesktop}\TikTok Shop Studio"; Filename: "{app}\TikTok Shop Studio.exe"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Instalando o componente de janela (WebView2)..."; Flags: waituntilterminated skipifdoesntexist; Check: PrecisaWebView2
Filename: "{app}\TikTok Shop Studio.exe"; Description: "Abrir o TikTok Shop Studio"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /T /IM ""TikTok Shop Studio.exe"""; Flags: runhidden; RunOnceId: "fechar"

[Code]
const WV2 = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function TemWebView2(Raiz: Integer; Chave: String): Boolean;
var V: String;
begin
  Result := RegQueryStringValue(Raiz, Chave, 'pv', V) and (V <> '') and (V <> '0.0.0.0');
end;

function PrecisaWebView2: Boolean;
begin
  Result := not (TemWebView2(HKLM, 'SOFTWARE\WOW6432Node\' + WV2) or TemWebView2(HKLM, 'SOFTWARE\' + WV2)
                 or TemWebView2(HKCU, 'Software\' + WV2));
end;

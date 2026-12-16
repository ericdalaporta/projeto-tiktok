<#
  Abre o Cenara neste computador com um comando:

      powershell -ExecutionPolicy Bypass -File .\iniciar.ps1

  O que faz: acha o Python do projeto (.venv) e o Node portátil (.venv\node), recompila o painel só se o código
  mudou, reaproveita um Cenara já aberto (não abre outro), escolhe uma porta livre, espera o servidor responder e
  abre o navegador. Nunca para um programa que não seja o Cenara deste projeto.

  Opções:
    -Porta 8765       porta preferida (se estiver ocupada por outro programa, usa a próxima livre)
    -SemNavegador     não abre o navegador
    -Reconstruir      recompila o painel mesmo sem mudança
    -Reiniciar        para o Cenara aberto nesta porta e abre de novo (útil depois de atualizar o código)
    -Parar            só para o Cenara aberto nesta porta
#>
param(
    [int]$Porta = 8765,
    [switch]$SemNavegador,
    [switch]$Reconstruir,
    [switch]$Reiniciar,
    [switch]$Parar
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$raiz = $PSScriptRoot

function Avisar([string]$msg) { Write-Host "  $msg" -ForegroundColor Yellow }
function Contar([string]$msg) { Write-Host "  $msg" }
function Falhar([string]$msg) { Write-Host ""; Write-Host "  Não foi possível abrir o Cenara: $msg" -ForegroundColor Red; exit 1 }

# ── uma instância do Cenara nesta porta? (a rota /saude responde com app=cenara; versões antigas, com ffmpeg/ffprobe)
function Test-Cenara([int]$p) {
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:$p/saude" -TimeoutSec 2
        return ($r.app -eq 'cenara') -or (($null -ne $r.ffmpeg) -and ($null -ne $r.ffprobe) -and ($null -ne $r.ok))
    } catch { return $false }
}

function Test-PortaLivre([int]$p) {
    $l = $null
    try {
        $l = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $p)
        $l.Start()
        return $true
    } catch { return $false } finally { if ($l) { $l.Stop() } }
}

# o processo que escuta na porta, só se for o servidor deste projeto (uvicorn app:app ou app.py)
function Get-ProcessoCenara([int]$p) {
    $con = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $con) { return $null }
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($con.OwningProcess)"
    if (-not $proc) { return $null }
    $cmd = [string]$proc.CommandLine
    if ($cmd -match 'uvicorn\s+app:app' -or $cmd -match '[\\/ ]app\.py') { return $proc }
    return $null
}

function Stop-Cenara([int]$p) {
    if (-not (Test-Cenara $p)) { Contar "Nenhum Cenara aberto na porta $p."; return }
    $proc = Get-ProcessoCenara $p
    if (-not $proc) { Falhar "a porta $p responde como Cenara, mas o processo não parece ser o servidor deste projeto; nada foi parado." }
    Stop-Process -Id $proc.ProcessId -Force
    for ($i = 0; $i -lt 20 -and -not (Test-PortaLivre $p); $i++) { Start-Sleep -Milliseconds 250 }
    Contar "Cenara parado (porta $p, processo $($proc.ProcessId))."
}

Write-Host ""
Write-Host "  Cenara" -ForegroundColor Cyan

if ($Parar) { Stop-Cenara $Porta; exit 0 }
if ($Reiniciar) { Stop-Cenara $Porta }

# ── já aberto? então só abre o navegador
if (Test-Cenara $Porta) {
    $url = "http://127.0.0.1:$Porta/"
    Contar "Já está aberto em $url (use -Reiniciar para abrir a versão atualizada)."
    if (-not $SemNavegador) { Start-Process $url }
    exit 0
}

# ── Python do projeto
$python = @("$raiz\.venv\Scripts\python.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $python = $cmd.Source; Avisar "Sem .venv no projeto; usando o Python do sistema ($python)." }
}
if (-not $python) { Falhar "Python não encontrado. Crie o ambiente: python -m venv .venv; .venv\Scripts\pip install -r requirements.txt" }
& $python -c "import fastapi, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) { Falhar "faltam pacotes no Python ($python). Rode: `"$python`" -m pip install -r requirements.txt" }

# ── ffmpeg (o vídeo final precisa dele): o do sistema ou um que esteja dentro da .venv
$ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ffmpeg) {
    $achado = Get-ChildItem -Path "$raiz\.venv" -Filter ffmpeg.exe -Recurse -Depth 2 -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($achado) { $env:PATH = "$($achado.DirectoryName);$env:PATH" }
    else { Avisar "ffmpeg não encontrado: o app abre, mas não monta vídeos. Instale o ffmpeg e coloque no PATH." }
}

# ── painel: recompila só se não existe ou se o código do frontend é mais novo que a última compilação
$painel = "$raiz\web\painel\index.html"
$front = "$raiz\frontend"
$precisa = $Reconstruir -or -not (Test-Path $painel)
if (-not $precisa) {
    $feito = (Get-Item $painel).LastWriteTimeUtc
    $novo = Get-ChildItem -Path "$front\src", "$front\public" -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTimeUtc -gt $feito } | Select-Object -First 1
    $config = Get-ChildItem -Path "$front\index.html", "$front\package.json", "$front\vite.config.ts" -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTimeUtc -gt $feito } | Select-Object -First 1
    $precisa = [bool]($novo -or $config)
}
if ($precisa) {
    $nodeDir = "$raiz\.venv\node"
    if (Test-Path "$nodeDir\node.exe") { $env:PATH = "$nodeDir;$env:PATH" }
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npm) {
        if (Test-Path $painel) { Avisar "Node não encontrado: usando o painel já compilado (pode estar desatualizado)." }
        else { Falhar "o painel não está compilado e o Node não foi encontrado (.venv\node ou no PATH)." }
    } else {
        Push-Location $front
        try {
            if (-not (Test-Path "$front\node_modules")) {
                Contar "Instalando as dependências do painel (só na primeira vez)..."
                & npm.cmd ci --no-audit --no-fund | Out-Null
                if ($LASTEXITCODE -ne 0) { Falhar "npm ci falhou. Rode 'npm ci' na pasta frontend para ver o erro." }
            }
            Contar "Compilando o painel..."
            # avisos do vite saem no stderr; no PowerShell 5.1 com 'Stop' eles viram erro fatal: vale só o código de saída
            $ErrorActionPreference = 'Continue'
            $saida = & npm.cmd run build 2>&1
            $ErrorActionPreference = 'Stop'
            if ($LASTEXITCODE -ne 0) { $saida | Select-Object -Last 15 | ForEach-Object { Write-Host "    $_" }; Falhar "a compilação do painel falhou (acima)." }
        } finally { Pop-Location }
    }
}

# ── porta: a preferida, ou a próxima livre
$p = $Porta
while (-not (Test-PortaLivre $p)) {
    if (Test-Cenara $p) { break }
    if ($p -ge $Porta + 20) { Falhar "nenhuma porta livre entre $Porta e $($Porta + 20)." }
    $p++
}
if ($p -ne $Porta) { Avisar "A porta $Porta está ocupada por outro programa; usando $p." }
$url = "http://127.0.0.1:$p/"
if (Test-Cenara $p) {
    Contar "Já está aberto em $url."
    if (-not $SemNavegador) { Start-Process $url }
    exit 0
}

# ── sobe o servidor em segundo plano (registro em data\logs), espera responder e abre o navegador
$logs = "$raiz\data\logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$saidaLog = "$logs\servidor-$p.log"
$erroLog = "$logs\servidor-$p.err.log"
$proc = Start-Process -FilePath $python -ArgumentList @('-m', 'uvicorn', 'app:app', '--host', '127.0.0.1', '--port', "$p", '--log-level', 'warning') `
    -WorkingDirectory $raiz -WindowStyle Hidden -RedirectStandardOutput $saidaLog -RedirectStandardError $erroLog -PassThru
Contar "Iniciando (processo $($proc.Id))..."
$pronto = $false
for ($i = 0; $i -lt 120; $i++) {
    if ($proc.HasExited) { break }
    if (Test-Cenara $p) { $pronto = $true; break }
    Start-Sleep -Milliseconds 500
}
if (-not $pronto) {
    if (Test-Path $erroLog) { Get-Content $erroLog -Tail 15 | ForEach-Object { Write-Host "    $_" } }
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
    Falhar "o servidor não respondeu em 60 s (registro em $erroLog)."
}
Write-Host ""
Write-Host "  Pronto: $url" -ForegroundColor Green
Contar "Para parar: powershell -ExecutionPolicy Bypass -File .\iniciar.ps1 -Parar -Porta $p"
if (-not $SemNavegador) { Start-Process $url }

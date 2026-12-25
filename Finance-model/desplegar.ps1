# Despliega o actualiza la aplicación en este ordenador. Solo -Red pide permiso de administrador,
# una vez, para abrir el puerto en el cortafuegos.
#   desplegar.cmd                 instala, arranca y deja la web en el inicio de sesión
#   desplegar.cmd -SinInicio      no la añade al inicio de sesión
#   desplegar.cmd -Red            permite entrar desde la red local, con clave. Se recuerda
#   desplegar.cmd -SoloLocal      vuelve a cerrarla a la red y descarta la clave
#   desplegar.cmd -Desinstalar    la para y quita los accesos directos; conserva tus datos
param([int]$Puerto = 8765, [switch]$SinInicio, [switch]$Red, [switch]$SoloLocal,
      [switch]$Desinstalar)
$ErrorActionPreference = "Stop"
$Raiz = $PSScriptRoot
Set-Location -LiteralPath $Raiz
$Url = "http://127.0.0.1:$Puerto"
$Regla = "InversionMensualWeb"
$Clave = Join-Path $Raiz "acceso.json"
$Inicio = Join-Path ([Environment]::GetFolderPath("Startup")) "Inversion mensual.lnk"
$Escritorio = Join-Path ([Environment]::GetFolderPath("Desktop")) "Inversion mensual.lnk"

function Stop-Web {
    Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
        Where-Object { $_.CommandLine -and $_.CommandLine.Contains("inversion_mensual.cli web") -and
                       $_.CommandLine.Contains($Raiz) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1
}

function New-Acceso([string]$Destino, [string]$Argumentos) {
    $acceso = (New-Object -ComObject WScript.Shell).CreateShortcut($Destino)
    $acceso.TargetPath = Join-Path $Raiz ".venv\Scripts\pythonw.exe"
    $acceso.Arguments = $Argumentos
    $acceso.WorkingDirectory = $Raiz
    $acceso.Save()
}

function Invoke-Administrador([string]$Orden) {
    try {
        $p = Start-Process powershell -Verb RunAs -Wait -PassThru -WindowStyle Hidden `
            -ArgumentList "-NoProfile -Command $Orden"
        return $p.ExitCode -eq 0
    } catch { return $false }    # Permiso rechazado.
}

function Test-Regla {
    $r = Get-NetFirewallRule -Name $Regla -ErrorAction SilentlyContinue
    if (-not $r) { return $false }
    return ($r | Get-NetFirewallPortFilter).LocalPort -eq "$Puerto"
}

function Remove-Regla {
    if (Get-NetFirewallRule -Name $Regla -ErrorAction SilentlyContinue) {
        if (-not (Invoke-Administrador "Remove-NetFirewallRule -Name $Regla")) {
            Write-Host "    No se ha quitado la regla del cortafuegos (permiso rechazado)."
        }
    }
}

if ($Desinstalar) {
    Stop-Web
    Remove-Regla
    Remove-Item -LiteralPath $Inicio, $Escritorio -ErrorAction SilentlyContinue
    Write-Host "Web parada y accesos directos eliminados. Tus datos siguen en $Raiz."
    exit 0
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    $respuesta = Read-Host "No encuentro uv. ¿Lo instalo con winget? (s/n)"
    if ($respuesta -ne "s") { Write-Host "Instala uv y vuelve a ejecutar este fichero."; exit 1 }
    winget install --id astral-sh.uv -e
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Host "uv no aparece todavía. Cierra esta ventana y ejecuta otra vez."; exit 1
    }
}

Write-Host "1/4 Entorno de Python"
Stop-Web    # Windows no deja actualizar librerías que están en uso.
uv sync --locked --extra ml --python 3.13
if ($LASTEXITCODE -ne 0) { Write-Host "uv no ha podido crear el entorno."; exit 1 }

Write-Host "2/4 Ficheros de configuración"
foreach ($par in @(@("config.ejemplo.toml", "config.toml"), @("universo.ejemplo.csv", "universo.csv"))) {
    if (-not (Test-Path -LiteralPath $par[1])) {
        Copy-Item -LiteralPath $par[0] -Destination $par[1]
        Write-Host "    creado $($par[1])"
    }
}

if ($SoloLocal) {
    Remove-Item -LiteralPath $Clave -ErrorAction SilentlyContinue
    Remove-Regla
    $Red = $false
} elseif (Test-Path -LiteralPath $Clave) { $Red = $true }    # Ya se activó antes.

if ($Red -and -not (Test-Regla)) {
    Write-Host "    Windows va a pedir permiso para abrir el puerto $Puerto a tu red privada."
    $orden = "Remove-NetFirewallRule -Name $Regla -ErrorAction SilentlyContinue; " +
             "New-NetFirewallRule -Name $Regla -DisplayName 'Inversion mensual (red local)' " +
             "-Direction Inbound -Action Allow -Protocol TCP -LocalPort $Puerto " +
             "-Profile Private -RemoteAddress LocalSubnet -ErrorAction Stop"
    [void](Invoke-Administrador $orden)
    if (-not (Test-Regla)) {
        Write-Host "    AVISO: el puerto sigue cerrado. Otros equipos no podrán entrar."
    }
}

Write-Host "3/4 Accesos directos"
$comun = "-m inversion_mensual.cli web --carpeta `"$Raiz`" --puerto $Puerto"
if ($Red) { $comun += " --red" }
New-Acceso $Escritorio $comun
if ($SinInicio) { Remove-Item -LiteralPath $Inicio -ErrorAction SilentlyContinue }
else { New-Acceso $Inicio "$comun --sin-navegador" }

Write-Host "4/4 Arranque"
Start-Process -FilePath (Join-Path $Raiz ".venv\Scripts\pythonw.exe") `
    -ArgumentList "$comun --sin-navegador" -WorkingDirectory $Raiz
$lista = $false
foreach ($i in 1..60) {
    Start-Sleep -Seconds 1
    try {
        $salud = Invoke-RestMethod "$Url/api/salud" -TimeoutSec 2
        if ($salud.app -eq "inversion-mensual") { $lista = $true; break }
    } catch { }
}
if (-not $lista) {
    Write-Host "La web no responde. Mira logs\web.log, o prueba otro puerto: desplegar.cmd -Puerto 8790"
    exit 1
}
Write-Host "Lista en $Url (acceso directo en el escritorio)."
if ($Red) {
    Write-Host "La dirección y la clave para otros equipos están en la pestaña «Otros equipos»."
    $publicas = @(Get-NetConnectionProfile -ErrorAction SilentlyContinue |
                  Where-Object { $_.NetworkCategory -eq "Public" })
    foreach ($perfil in $publicas) {
        Write-Host "AVISO: la red '$($perfil.Name)' es pública para Windows y bloqueará el acceso."
        Write-Host "  Si es la de tu casa: Configuración > Red e Internet > propiedades > Red privada."
    }
    Start-Process "$Url/acceso"
} else { Start-Process $Url }

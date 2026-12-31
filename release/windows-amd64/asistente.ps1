# EPBTC Windows setup - CP51 laboratory build R4. No password collection.
# Windows PowerShell 5.1. Run via INSTALAR_EPBTC.cmd as the normal Windows user.
param([switch]$English,[switch]$Resume)
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$env:WSL_UTF8='1'
Add-Type -AssemblyName System.Windows.Forms
$script:EN = $English -or ((Get-UICulture).TwoLetterISOLanguageName -ne 'es')
function T([string]$Es,[string]$En) { if ($script:EN) { $En } else { $Es } }
function Log([string]$Es,[string]$En) { Write-Host ("[" + (Get-Date -Format 'HH:mm:ss') + "] " + (T $Es $En)) }
function Ask([string]$Es,[string]$En) {
    return ([System.Windows.Forms.MessageBox]::Show((T $Es $En),'EPBTC',[System.Windows.Forms.MessageBoxButtons]::YesNo,[System.Windows.Forms.MessageBoxIcon]::Question) -eq [System.Windows.Forms.DialogResult]::Yes)
}
function Note([string]$Es,[string]$En,[bool]$Problem=$false) {
    $icon = if($Problem){[System.Windows.Forms.MessageBoxIcon]::Warning}else{[System.Windows.Forms.MessageBoxIcon]::Information}
    [void][System.Windows.Forms.MessageBox]::Show((T $Es $En),'EPBTC',[System.Windows.Forms.MessageBoxButtons]::OK,$icon)
}
function Capture([string[]]$A) {
    $ErrorActionPreference = 'Continue'
    $out = & $script:Wsl @A 2>&1
    $code = $LASTEXITCODE
    $str = (($out | ForEach-Object { $_.ToString() }) -join "`n") -replace "`0",''
    [pscustomobject]@{ Code=$code; Text=$str.Trim() }
}
function RunWsl([string[]]$A) {
    Write-Host ('wsl.exe ' + ($A -join ' '))
    $ErrorActionPreference = 'Continue'
    & $script:Wsl @A 2>&1 | ForEach-Object { Write-Host (([string]$_).Replace([string][char]0,'')) }
    $code=$LASTEXITCODE
    if ($code -ne 0) { throw "WSL exit code: $code" }
}
function SameHash([string]$File,[string]$Hash) {
    return ((Test-Path -LiteralPath $File -PathType Leaf) -and ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -eq $Hash))
}
function StageFiles {
    $names = @('INSTALAR_EPBTC.cmd','asistente.ps1','wsl-admin.ps1','instalar-linux.sh','validar-ubuntu.py','LEEME.txt')
    foreach($name in $names) {
        $from=Join-Path $PSScriptRoot $name
        $to=Join-Path $script:AppDir $name
        if(-not (Test-Path -LiteralPath $from -PathType Leaf)){throw "Missing file: $name"}
        if([IO.Path]::GetFullPath($from) -ne [IO.Path]::GetFullPath($to)) {
            Copy-Item -LiteralPath $from -Destination $to -Force
        }
    }
}
function BootID { return (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o') }
function RequestRestart {
    $cmd = Join-Path $script:AppDir 'INSTALAR_EPBTC.cmd'
    if(Ask 'Windows necesita reiniciarse para completar WSL. Guarda cualquier trabajo abierto. ¿Reiniciar ahora y continuar automáticamente al iniciar sesión?' 'Windows needs a restart to complete WSL. Save open work. Restart now and resume automatically at sign-in?') {
        $runOnce='HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce'
        if(-not (Test-Path $runOnce)){New-Item -Path $runOnce -Force | Out-Null}
        $value = '"' + (Join-Path $env:SystemRoot 'System32\cmd.exe') + '" /d /c ""' + $cmd + '" resume"'
        New-ItemProperty -Path $runOnce -Name 'EPBTCSetupResume' -PropertyType String -Value $value -Force | Out-Null
        & (Join-Path $env:SystemRoot 'System32\shutdown.exe') /r /t 10
        if($LASTEXITCODE -ne 0){throw 'Windows could not schedule restart'}
    } else {
        Note 'Cuando reinicies Windows, abre otra vez INSTALAR_EPBTC.cmd. No necesitas repetir los pasos completados.' 'After restarting Windows, open INSTALAR_EPBTC.cmd again. Completed steps will be reused.'
    }
}
function ElevatedWSL([ValidateSet('install','update')][string]$Action) {
    # Only the fixed WSL helper is elevated, not the user-scoped EPBTC setup.
    # Pipe permissions allow the current user and Windows administrators,
    # including an alternate administrator approved through UAC.
    $pipeName='EPBTC-WSL-'+[guid]::NewGuid().ToString('N')
    $acl=New-Object System.IO.Pipes.PipeSecurity
    $userSid=[Security.Principal.WindowsIdentity]::GetCurrent().User
    foreach($sid in @($userSid,([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')),([Security.Principal.SecurityIdentifier]::new('S-1-5-18')))){
        $rule=[System.IO.Pipes.PipeAccessRule]::new($sid,[System.IO.Pipes.PipeAccessRights]::FullControl,[Security.AccessControl.AccessControlType]::Allow)
        $acl.AddAccessRule($rule)
    }
    $server=[System.IO.Pipes.NamedPipeServerStream]::new($pipeName,[System.IO.Pipes.PipeDirection]::In,1,[System.IO.Pipes.PipeTransmissionMode]::Byte,[System.IO.Pipes.PipeOptions]::Asynchronous,4096,4096,$acl)
    $reader=$null
    $p=$null
    try {
        # Keep the UAC command short. The elevated process reads the helper
        # once into memory, hashes those exact bytes, then executes only that
        # verified in-memory copy. It receives no mutable command from the pipe.
        $helper=Join-Path $PSScriptRoot 'wsl-admin.ps1'
        $expected='1295540b7bf7c6b71b49e532aac7ecda3206ac0271778ff28bf2859e9bc74c0f'
        if(-not (SameHash $helper $expected)){throw 'Bundled WSL administrative helper integrity check failed.'}
        $pathLiteral=$helper.Replace("'","''")
        $prefix = '$epbtcPipe=''' + $pipeName + ''';$epbtcAction=''' + $Action + ''';'
        $loader = '$ErrorActionPreference=''Stop'';$b=[IO.File]::ReadAllBytes(''' + $pathLiteral + ''');'
        $loader += 'if(([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($b))).Replace(''-'','''').ToLowerInvariant() -ne ''' + $expected + '''){exit 2};'
        $loader += '& ([scriptblock]::Create([Text.Encoding]::UTF8.GetString($b)));exit $LASTEXITCODE'
        $encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($prefix+$loader))
        $connecting=$server.BeginWaitForConnection($null,$null)
        $ps=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
        Log 'Windows solicitará una autorización administrativa. Se reutilizará para todos los pasos de WSL de esta sesión.' 'Windows will request administrator approval once for all WSL steps in this session.'
        $p=Start-Process -FilePath $ps -ArgumentList @('-NoLogo','-NoProfile','-NonInteractive','-EncodedCommand',$encoded) -Verb RunAs -PassThru -WindowStyle Hidden -WorkingDirectory (Join-Path $env:SystemRoot 'System32')
        $deadline=(Get-Date).AddSeconds(60)
        while(-not $connecting.IsCompleted){
            if($p.HasExited){throw ("Administrative WSL helper exited before diagnostics connected: "+$p.ExitCode+". Verify UAC and helper file access/integrity.")}
            if((Get-Date) -gt $deadline){throw 'Administrative WSL helper did not connect. Verify UAC and the Windows setup log.'}
            [void]$connecting.AsyncWaitHandle.WaitOne(250)
        }
        $server.EndWaitForConnection($connecting)
        $reader=[IO.StreamReader]::new($server,[Text.UTF8Encoding]::new($false))
        while($true){
            $line=$reader.ReadLine()
            if($null -eq $line){break}
            Write-Host $line
        }
        $p.WaitForExit()
        if($p.ExitCode -notin @(0,3010,1641)){throw "WSL administrative preparation failed: $($p.ExitCode). See the detailed ADMIN ERROR above."}
        return $p.ExitCode
    } finally {
        if($null -ne $reader){$reader.Dispose()} else {$server.Dispose()}
        if($null -ne $p){$p.Dispose()}
    }
}
function GetDistroVersion {
    # Match only the exact dedicated distro, independent of translated status.
    $list = Capture @('--list','--verbose')
    $rx = '(?m)^\s*\*?\s*' + [regex]::Escape($script:Distro) + '\s+[^\r\n]*?\s+([12])\s*$'
    $m=[regex]::Match($list.Text,$rx)
    if($m.Success){return [int]$m.Groups[1].Value}
    # If listing has failed, never assume a previously registered instance is absent.
    $registry='HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss'
    if(Test-Path $registry){
        foreach($k in @(Get-ChildItem $registry -ErrorAction Stop)){
            $p=Get-ItemProperty $k.PSPath -ErrorAction Stop
            if($p.PSObject.Properties.Name -contains 'DistributionName'){
                if($p.DistributionName -eq $script:Distro){throw "Existing distribution found but WSL cannot report its version: $($list.Text)"}
            }
        }
    }
    return 0
}
function SetProvisioning {
    $cloudDir=Join-Path $env:USERPROFILE '.cloud-init'
    if(-not (Test-Path -LiteralPath $cloudDir)){New-Item -ItemType Directory -Path $cloudDir | Out-Null}
    $cloudFile=Join-Path $cloudDir ($script:Distro+'.user-data')
    $cfg=@'
#cloud-config
users:
  - name: epbtc
    gecos: EPBTC local user
    shell: /bin/bash
    lock_passwd: true
    sudo: []
write_files:
  - path: /etc/epbtc-windows-provisioned
    owner: root:root
    permissions: '0644'
    content: |
      EPBTC-WINDOWS-CP51-v1
  - path: /etc/wsl.conf
    append: true
    content: |

      [user]
      default=epbtc
'@
    $cfg=$cfg.Replace("`r`n","`n")+"`n"
    if(Test-Path -LiteralPath $cloudFile){
        $current=[IO.File]::ReadAllText($cloudFile).Replace("`r`n","`n")
        $legacy=$cfg.Replace("    sudo: []`n","    sudo: []`n    groups: []`n")
        if($current -eq $legacy){
            # Only upgrade the exact old template when provisioning a new instance.
            [IO.File]::WriteAllText($cloudFile,$cfg,(New-Object System.Text.UTF8Encoding($false)))
        } elseif($current -ne $cfg){throw "Unrelated cloud-init configuration exists: $cloudFile"}
    } else {
        [IO.File]::WriteAllText($cloudFile,$cfg,(New-Object System.Text.UTF8Encoding($false)))
    }
}
function Fetch([string]$Name,[string]$Hash,[long]$Size) {
    $dest=Join-Path $script:Downloads $Name
    if(SameHash $dest $Hash){
        if((Get-Item -LiteralPath $dest).Length -eq $Size){Log "Verificado: $Name" "Verified: $Name"; return}
    }
    $progressPreference='SilentlyContinue'
    $urls=@(
      "https://github.com/angelemprender/EPBTC/releases/download/v1.0.0-rc1-cp51/$Name",
      "https://raw.githubusercontent.com/angelemprender/EPBTC/94359417b6df20aa2fdf17001a7878633f7f60fe/release/linux-amd64/$Name"
    )
    $partial=$dest+'.part'
    foreach($url in $urls){
        Log "Descargando $Name desde el repositorio oficial..." "Downloading $Name from the official repository..."
        if(Test-Path -LiteralPath $partial){Remove-Item -LiteralPath $partial -Force}
        try {
            Invoke-WebRequest -Uri $url -UseBasicParsing -OutFile $partial -TimeoutSec 300
        } catch {
            Write-Warning "Download failed: $($_.Exception.Message)"
            continue
        }
        if(-not (SameHash $partial $Hash)){throw "SHA-256 mismatch: $Name. Installation stopped."}
        if((Get-Item -LiteralPath $partial).Length -ne $Size){throw "Size mismatch: $Name"}
        Move-Item -LiteralPath $partial -Destination $dest -Force
        Log "SHA-256 correcto: $Name" "SHA-256 verified: $Name"
        return
    }
    throw "Could not download official package: $Name"
}
function ToLinuxPath([string]$Path) {
    $r=Capture @('-d',$script:Distro,'-u','root','--exec','/usr/bin/wslpath','-a','-u',$Path)
    if($r.Code -ne 0){throw "wslpath: $($r.Text)"}
    $lines=@($r.Text -split '[\r\n]+' | Where-Object {$_ -like '/mnt/*'})
    if($lines.Count -ne 1){throw "Unexpected WSL mount path: $($r.Text)"}
    return $lines[0]
}
function AddShortcuts {
    $group=Join-Path ([Environment]::GetFolderPath('Programs')) 'EPBTC'
    if(-not (Test-Path -LiteralPath $group)){New-Item -ItemType Directory -Path $group | Out-Null}
    $shell=New-Object -ComObject WScript.Shell
    $links=@(
      @{Name='EPBTC Node (lab)'; Args="-d $script:Distro -u epbtc --cd ~ --exec /usr/local/bin/epbtc-windows-node"; Desc='EPBTC local node - no mining'},
      @{Name='EPBTC Wallet'; Args="-d $script:Distro -u epbtc --cd ~ --exec /usr/local/bin/epbtc-windows-wallet"; Desc='EPBTC Wallet (WSLg)'}
    )
    foreach($v in $links){
        $path=Join-Path $group ($v.Name+'.lnk')
        if(Test-Path -LiteralPath $path){
            $s=$shell.CreateShortcut($path)
            if($s.TargetPath -ne $script:Wsl -or $s.Arguments -ne $v.Args){throw "Existing shortcut differs: $path"}
        } else {
            $s=$shell.CreateShortcut($path)
            $s.TargetPath=$script:Wsl
            $s.Arguments=$v.Args
            $s.Description=$v.Desc
            $s.WorkingDirectory=$script:AppDir
            $s.Save()
        }
    }
}
$script:Distro='EPBTC-Ubuntu-24.04'
$script:Wsl=Join-Path $env:SystemRoot 'System32\wsl.exe'
$script:AppDir=Join-Path $env:LOCALAPPDATA 'ANGEL EMPRENDER\EPBTC-Windows'
$script:Downloads=Join-Path $script:AppDir 'packages'
$script:Result=0
$transcript=$false
$mutex=$null
try {
    # User-scoped lock; no server, credentials or broad privileged agent.
    $mutex=New-Object System.Threading.Mutex($false,'Local\EPBTCWindowsSetupCP51')
    if(-not $mutex.WaitOne(0)){throw 'Another EPBTC setup is already running'}
    $os=Get-CimInstance Win32_OperatingSystem
    $build=[int]$os.BuildNumber
    if(-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITEW6432 -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or $build -lt 22000){
        throw 'This laboratory installer supports 64-bit x86 Windows 11 only. Use 64-bit PowerShell.'
    }
    if(-not (Test-Path -LiteralPath $script:Wsl)){throw 'wsl.exe is absent from this Windows installation'}
    $drive=[IO.Path]::GetPathRoot($script:AppDir)
    $disk=New-Object System.IO.DriveInfo($drive)
    if($disk.AvailableFreeSpace -lt 15GB){throw 'At least 15 GB of free disk space is required'}
    $authorizedResume = $Resume -and ([IO.Path]::GetFullPath($PSScriptRoot) -eq [IO.Path]::GetFullPath($script:AppDir)) -and (Test-Path -LiteralPath (Join-Path $script:AppDir 'pending-reboot.txt'))
    if(-not $authorizedResume -and -not (Ask 'Se preparará WSL2 y una instancia Ubuntu 24.04 dedicada a EPBTC. Se instalarán el nodo y la billetera oficiales sin abrir la red pública ni iniciar minería. Windows solicitará permiso administrativo una vez por sesión cuando sea necesario. No se recogerá ninguna contraseña. ¿Continuar?' 'This will prepare WSL2 and a dedicated Ubuntu 24.04 instance, installing the official node and wallet. No public network or mining will start. Windows will request administrator approval once per session when needed. No passwords will be collected. Continue?')){exit 0}
    New-Item -ItemType Directory -Path $script:AppDir,$script:Downloads -Force | Out-Null
    StageFiles
    $log=Join-Path $script:AppDir ('EPBTC_INSTALACION_'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
    Start-Transcript -Path $log | Out-Null
    $transcript=$true
    Log 'Asistente EPBTC CP51 R4 - laboratorio Windows' 'EPBTC CP51 R4 - Windows laboratory setup'
    Log 'Origen: github.com/angelemprender/EPBTC' 'Source: github.com/angelemprender/EPBTC'
    $pending=Join-Path $script:AppDir 'pending-reboot.txt'
    if(Test-Path -LiteralPath $pending){
        if((Get-Content -LiteralPath $pending -Raw).Trim() -eq (BootID)){
            RequestRestart
            exit 0
        }
        Remove-Item -LiteralPath $pending -Force
    }
    Log 'Comprobando WSL y plataforma de máquina virtual...' 'Checking WSL and Virtual Machine Platform...'
    $wv=Capture @('--version')
    Write-Host ("wsl --version exit code: "+$wv.Code)
    Write-Host $wv.Text
    $feature=Get-CimInstance Win32_OptionalFeature -Filter "Name='VirtualMachinePlatform'" -ErrorAction SilentlyContinue
    if($null -eq $feature){Write-Host 'VirtualMachinePlatform state: unknown'} else {Write-Host ("VirtualMachinePlatform InstallState: "+$feature.InstallState)}
    try {
        Get-CimInstance Win32_Processor | Select-Object Name,VirtualizationFirmwareEnabled,SecondLevelAddressTranslationExtensions,VMMonitorModeExtensions | Format-List | Out-String | Write-Host
        Get-CimInstance Win32_ComputerSystem | Select-Object HypervisorPresent | Format-List | Out-String | Write-Host
    } catch { Write-Warning ('Virtualization diagnostics unavailable: '+$_.Exception.Message) }
    $vm=[regex]::Match($wv.Text,'\b\d+\.\d+\.\d+(?:\.\d+)?\b')
    $versionReady=($wv.Code -eq 0 -and $vm.Success -and ([version]$vm.Value -ge [version]'2.4.10'))
    $featureReady=($null -ne $feature -and $feature.InstallState -eq 1)
    if(-not $versionReady -or -not $featureReady){
        $action=if($wv.Code -eq 0 -and $vm.Success){'update'}else{'install'}
        $attempt=Join-Path $script:AppDir 'wsl-r2-preparation-requested.txt'
        if(Test-Path -LiteralPath $attempt){
            throw 'WSL preparation previously completed but WSL is not ready. See the detailed log; automatic retry is stopped to avoid a reboot loop.'
        }
        $exitCode=ElevatedWSL $action
        if($exitCode -in @(3010,1641)){
            [IO.File]::WriteAllText($attempt,(BootID))
            [IO.File]::WriteAllText($pending,(BootID))
            RequestRestart
            exit 0
        }
        # A successful helper that needed no reboot must still pass the user-side check.
        $wv=Capture @('--version')
        Write-Host $wv.Text
        $vm=[regex]::Match($wv.Text,'\b\d+\.\d+\.\d+(?:\.\d+)?\b')
        $feature=Get-CimInstance Win32_OptionalFeature -Filter "Name='VirtualMachinePlatform'" -ErrorAction SilentlyContinue
        $versionReady=($wv.Code -eq 0 -and $vm.Success -and ([version]$vm.Value -ge [version]'2.4.10'))
        if(-not $versionReady -or $null -eq $feature -or $feature.InstallState -ne 1){
            throw 'WSL administrative helper completed but user-side WSL validation failed.'
        }
    }
    Log 'PASS: WSL compatible y plataforma de máquina virtual habilitada.' 'PASS: compatible WSL and Virtual Machine Platform enabled.'
    $owned=Join-Path $script:AppDir 'dedicated-distro.txt'
    $distroVersion=GetDistroVersion
    $validationMode=if($distroVersion -gt 0){'--resume'}else{'--fresh'}
    if($distroVersion -gt 0 -and (-not (Test-Path -LiteralPath $owned) -or (Get-Content -LiteralPath $owned -Raw).Trim() -ne $script:Distro)){
        throw 'A same-name WSL instance exists and was not created by this setup. No changes made.'
    }
    if($distroVersion -eq 0){
        SetProvisioning
        [IO.File]::WriteAllText($owned,$script:Distro)
        $location=Join-Path $script:AppDir 'Ubuntu-24.04'
        if(Test-Path -LiteralPath $location){
          if(@(Get-ChildItem -LiteralPath $location -Force).Count -gt 0){throw 'An existing Ubuntu data directory was found; setup will not overwrite it'}
        }
        Log 'Descargando Ubuntu 24.04 LTS. Puede tardar varios minutos...' 'Downloading Ubuntu 24.04 LTS. This may take several minutes...'
        RunWsl @('--install','-d','Ubuntu-24.04','--name',$script:Distro,'--location',$location,'--no-launch','--web-download')
        $distroVersion=GetDistroVersion
        if($distroVersion -eq 0){throw 'Dedicated Ubuntu installation is not registered'}
    }
    if($distroVersion -eq 1){
        RunWsl @('--set-version',$script:Distro,'2')
        if((GetDistroVersion) -ne 2){throw 'Dedicated Ubuntu is not WSL2'}
    }
    Log 'Preparando la instancia dedicada. No introduzcas contraseñas en PowerShell.' 'Preparing the dedicated instance. Do not enter passwords in PowerShell.'
    $validator=ToLinuxPath (Join-Path $script:AppDir 'validar-ubuntu.py')
    $validatorLanguage=if($script:EN){'en'}else{'es'}
    RunWsl @('-d',$script:Distro,'-u','root','--exec','/usr/bin/python3',$validator,$validationMode,$validatorLanguage)
    Log 'PASS: instancia Ubuntu y usuario dedicado verificados.' 'PASS: Ubuntu instance and dedicated user verified.' 
    [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
    Fetch 'EPBTC_NODE_LINUX.deb' 'cc93b7c6c1a47a0739f9b2b061585e4ec1adb2ebd33fb3c219007553358bc3b7' 10807952
    Fetch 'EPBTC_WALLET_LINUX.deb' '865c01587551a96cf757ba3d7d0f31450a28c653f5705c3f35a05a4e93748837' 37640
    $installLinux=ToLinuxPath (Join-Path $script:AppDir 'instalar-linux.sh')
    $pkgLinux=ToLinuxPath $script:Downloads
    Log 'Instalando paquetes, dependencias y verificando los binarios...' 'Installing packages and dependencies, then verifying binaries...'
    RunWsl @('-d',$script:Distro,'-u','root','--exec','/bin/bash',$installLinux,$pkgLinux)
    AddShortcuts
    Log 'Comprobando la wallet y pantalla WSLg...' 'Checking the wallet launcher and WSLg display...'
    RunWsl @('-d',$script:Distro,'-u','epbtc','--exec','/bin/bash',$installLinux,'--gui-test')
    Log 'PASS: paquetes EPBTC, integridad, lanzador wallet y Tk/WSLg.' 'PASS: EPBTC packages, integrity, wallet launcher and Tk/WSLg.'
    Note ("Instalación completada. Abre el menú Inicio > EPBTC > EPBTC Node (lab) y EPBTC Wallet cuando quieras probarlos. No se ha iniciado el nodo ni la minería.`n`nRegistro: $log") ("Setup completed. Open Start > EPBTC > EPBTC Node (lab) and EPBTC Wallet when ready to test. The node and mining have not started.`n`nLog: $log")
} catch {
    $script:Result=1
    Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    if($transcript){
        Note ("Instalación no completada. No borres datos ni reinstales Windows. Envíanos el registro de la prueba:`n$log`n`n"+$_.Exception.Message) ("Setup incomplete. Do not delete data or reinstall Windows. Send the test log:`n$log`n`n"+$_.Exception.Message) $true
    } else {
        Note ("Instalación no completada: "+$_.Exception.Message) ("Setup incomplete: "+$_.Exception.Message) $true
    }
} finally {
    if($transcript){Stop-Transcript | Out-Null}
    if($null -ne $mutex){try{$mutex.ReleaseMutex()}catch{}; $mutex.Dispose()}
}
exit $script:Result

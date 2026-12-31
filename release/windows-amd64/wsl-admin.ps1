# EPBTC R2: fixed, temporary Windows administration helper.
# Invoked only by the parent via an encoded command after Windows UAC.
# The helper writes diagnostics to a one-way pipe; it receives no commands,
# passwords or other input from the pipe. No elevated task or service persists.
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$env:WSL_UTF8='1'
$pipe = $null
$writer = $null
$rc = 1
$work = $null

function AdminLog([string]$Message) {
    $writer.WriteLine($Message)
}
function NativeResult([string]$Exe,[string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'
    AdminLog ('> ' + $Exe + ' ' + ($Arguments -join ' '))
    $lines = New-Object 'System.Collections.Generic.List[string]'
    & $Exe @Arguments 2>&1 | ForEach-Object {
        $line = ([string]$_).Replace([string][char]0,'')
        $lines.Add($line)
        AdminLog $line
    }
    $code = $LASTEXITCODE
    AdminLog ("Exit code: $code")
    return [pscustomobject]@{ Code=$code; Text=($lines -join "`n") }
}
function ReadyVersion($Result) {
    if($Result.Code -ne 0){return $false}
    $match=[regex]::Match($Result.Text,'\b\d+\.\d+\.\d+(?:\.\d+)?\b')
    if(-not $match.Success){return $false}
    return ([version]$match.Value -ge [version]'2.4.10')
}
function NewPrivateDirectory {
    $dir = Join-Path (Join-Path $env:SystemRoot 'Temp') ('EPBTC-WSL-' + [guid]::NewGuid().ToString('N'))
    $acl = New-Object System.Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true,$false)
    foreach($sidText in @('S-1-5-32-544','S-1-5-18')){
        $sid = New-Object System.Security.Principal.SecurityIdentifier($sidText)
        $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
            $sid,[System.Security.AccessControl.FileSystemRights]::FullControl,
            ([System.Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [System.Security.AccessControl.InheritanceFlags]::ObjectInherit),
            [System.Security.AccessControl.PropagationFlags]::None,
            [System.Security.AccessControl.AccessControlType]::Allow)
        $acl.AddAccessRule($rule)
    }
    [void][IO.Directory]::CreateDirectory($dir,$acl)
    return $dir
}
try {
    if($epbtcPipe -notmatch '^EPBTC-WSL-[0-9a-f]{32}$' -or $epbtcAction -notin @('install','update')){
        throw 'Invalid helper parameters.'
    }
    $pipe=[System.IO.Pipes.NamedPipeClientStream]::new('.',$epbtcPipe,[System.IO.Pipes.PipeDirection]::Out)
    $pipe.Connect(30000)
    $writer=[IO.StreamWriter]::new($pipe,[Text.UTF8Encoding]::new($false))
    $writer.AutoFlush=$true
    $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
    $principal=[Security.Principal.WindowsPrincipal]::new($identity)
    if(-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
        throw 'Windows administrator approval was not granted.'
    }
    AdminLog 'Windows UAC approved. Reusing this temporary administrative process for WSL only.'
    $wsl=Join-Path $env:SystemRoot 'System32\wsl.exe'
    $dism=Join-Path $env:SystemRoot 'System32\dism.exe'
    $msiexec=Join-Path $env:SystemRoot 'System32\msiexec.exe'
    $before=NativeResult $wsl @('--version')
    $needsRestart=$false

    # Do not reinstall an already compatible WSL runtime.
    if(-not (ReadyVersion $before)){
        if($epbtcAction -eq 'install'){
            $primary=NativeResult $wsl @('--install','--no-distribution','--web-download')
        } else {
            $primary=NativeResult $wsl @('--update','--web-download')
        }
        if($primary.Code -in @(0,3010,1641)){
            $needsRestart=$true
            AdminLog 'Official WSL command completed; Windows will verify after restart.'
        } else {
            AdminLog 'Official WSL command failed; checking partial installation and Microsoft MSI fallback.'
            $after=NativeResult $wsl @('--version')
            if(-not (ReadyVersion $after)){
                # Microsoft documents this direct MSI + VirtualMachinePlatform
                # route for WSL installations without the Store.
                $work=NewPrivateDirectory
                [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
                $ProgressPreference='SilentlyContinue'
                $release=Invoke-RestMethod -Uri 'https://api.github.com/repos/microsoft/WSL/releases/latest' -Headers @{'User-Agent'='EPBTC-Windows-Setup-R2';'Accept'='application/vnd.github+json'} -TimeoutSec 120
                if($release.draft -or $release.prerelease){throw 'Refusing WSL draft or prerelease.'}
                $assets=@($release.assets | Where-Object {$_.name -match '^wsl\.[0-9]+(?:\.[0-9]+){2,3}\.x64\.msi$'})
                if($assets.Count -ne 1){throw 'Microsoft stable release did not expose exactly one x64 WSL MSI.'}
                $asset=$assets[0]
                $url=[uri]$asset.browser_download_url
                $expectedPrefix='/microsoft/WSL/releases/download/'
                if($url.Scheme -ne 'https' -or $url.Host -ne 'github.com' -or -not $url.IsDefaultPort -or $url.UserInfo -or $url.Query -or $url.Fragment -or -not $url.AbsolutePath.StartsWith($expectedPrefix,[StringComparison]::OrdinalIgnoreCase) -or ($url.AbsolutePath.Split('/')[-1] -ne $asset.name)){
                    throw 'Unexpected Microsoft WSL release asset URL.'
                }
                $msi=Join-Path $work $asset.name
                AdminLog ("Downloading signed Microsoft WSL MSI: " + $asset.name)
                Invoke-WebRequest -Uri $url.AbsoluteUri -UseBasicParsing -OutFile $msi -TimeoutSec 900
                if((Get-Item -LiteralPath $msi).Length -ne [long]$asset.size){throw 'WSL MSI size mismatch.'}
                $sig=Get-AuthenticodeSignature -LiteralPath $msi
                if($sig.Status -ne 'Valid' -or $null -eq $sig.SignerCertificate){
                    throw ('WSL MSI signature not valid: ' + $sig.Status)
                }
                $signer=$sig.SignerCertificate.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false)
                if($signer -ne 'Microsoft Corporation'){throw ('Unexpected WSL MSI signer: ' + $signer)}
                AdminLog ("Authenticode verified: $signer")
                AdminLog ('MSI SHA-256: ' + (Get-FileHash -LiteralPath $msi -Algorithm SHA256).Hash)
                $msilog=Join-Path $work 'wsl-msi.log'
                # Paths are inside the administrator-only temporary directory.
                $arguments='/i "'+$msi+'" /quiet /norestart /L*v "'+$msilog+'"'
                $p=Start-Process -FilePath $msiexec -ArgumentList $arguments -Wait -PassThru
                AdminLog ("Windows Installer exit code: " + $p.ExitCode)
                if($p.ExitCode -notin @(0,3010,1641)){
                    if(Test-Path -LiteralPath $msilog){
                        AdminLog 'Windows Installer diagnostics (last 100 lines):'
                        Get-Content -LiteralPath $msilog -Tail 100 | ForEach-Object { AdminLog ([string]$_) }
                    }
                    throw ("Microsoft WSL MSI installation failed: " + $p.ExitCode)
                }
            } else {
                AdminLog 'WSL runtime is already compatible after the first attempt.'
            }
            $needsRestart=$true
        }
    } else {
        AdminLog 'Compatible WSL runtime already installed; checking platform only.'
    }

    $feature=Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform
    AdminLog ("VirtualMachinePlatform state: " + $feature.State)
    if([string]$feature.State -eq 'EnablePending'){
        $needsRestart=$true
    } elseif([string]$feature.State -ne 'Enabled'){
        $enabled=NativeResult $dism @('/Online','/Enable-Feature','/FeatureName:VirtualMachinePlatform','/All','/NoRestart')
        if($enabled.Code -notin @(0,3010,1641)){throw ("VirtualMachinePlatform installation failed: " + $enabled.Code)}
        $needsRestart=$true
    }
    if($needsRestart){
        AdminLog 'WSL preparation completed. Restart required before validation.'
        $rc=3010
    } else {
        $rc=0
        AdminLog 'WSL runtime and VirtualMachinePlatform already ready; no restart requested.'
    }
} catch {
    if($null -ne $writer){
        try { AdminLog ('ADMIN ERROR: '+$_.Exception.Message) } catch {}
    }
    $rc=1
} finally {
    if($null -ne $work -and (Test-Path -LiteralPath $work)){
        try { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction Stop } catch {
            if($null -ne $writer){try{AdminLog ('Temporary WSL download cleanup: '+$_.Exception.Message)}catch{}}
        }
    }
    if($null -ne $writer){$writer.Dispose()} elseif($null -ne $pipe){$pipe.Dispose()}
}
exit $rc

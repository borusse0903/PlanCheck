param(
    [Parameter(Mandatory)]
    [string]$BuildDirectory,
    [string]$RequiredFile = 'PlanCheck.exe'
)

$ErrorActionPreference = 'Stop'
$thumbprint = '68CEE60ACC07E3A03A48DEF96A79E603B20F4294'
$personalPath = "Cert:\CurrentUser\My\$thumbprint"
$rootPath = "Cert:\LocalMachine\Root\$thumbprint"

if (-not $env:CODE_SIGNING_PFX -or -not $env:CODE_SIGNING_PASSWORD) {
    throw 'Both Windows signing secrets are required.'
}

# Keep the signing credentials out of child-process environments.
$password = ConvertTo-SecureString $env:CODE_SIGNING_PASSWORD -AsPlainText -Force
$pfxBase64 = $env:CODE_SIGNING_PFX
$env:CODE_SIGNING_PASSWORD = $null
$env:CODE_SIGNING_PFX = $null

$launcher = Join-Path $BuildDirectory $RequiredFile
if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
    throw "The required binary is missing: $RequiredFile."
}
# The bundled Python and Qt binaries under runtime come from third parties.
$targets = Get-ChildItem -LiteralPath $BuildDirectory -Force |
    Where-Object Name -ne 'runtime' |
    ForEach-Object {
        if ($_.PSIsContainer) { Get-ChildItem -LiteralPath $_.FullName -File -Recurse -Force }
        else { $_ }
    } | Where-Object Extension -in '.exe', '.msi'

$sdkBin = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin'
$signTool = Get-ChildItem -LiteralPath $sdkBin -Directory |
    Where-Object { $_.Name -match '^\d+\.\d+\.\d+\.\d+$' } |
    Sort-Object { [version]$_.Name } -Descending |
    ForEach-Object { Join-Path $_.FullName 'x64\signtool.exe' } |
    Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
    Select-Object -First 1
if (-not $signTool) { throw 'Windows SDK SignTool was not found.' }

if (Test-Path -LiteralPath $personalPath) { throw 'The signing certificate already exists in CurrentUser\My.' }
$needsTrust = -not (Test-Path -LiteralPath $rootPath)
$temp = Join-Path $env:RUNNER_TEMP ([guid]::NewGuid().ToString())
$pfxPath = Join-Path $temp 'signing.pfx'
$keyBytes = $null
$importAttempted = $false
$trustAttempted = $false

$verified = @()
try {
    try {
        $null = New-Item -Path $temp -ItemType Directory
        $keyBytes = [Convert]::FromBase64String($pfxBase64)
        [IO.File]::WriteAllBytes($pfxPath, $keyBytes)
        $data = Get-PfxData -FilePath $pfxPath -Password $password
        if (@($data.EndEntityCertificates).Count -ne 1 -or
            $data.EndEntityCertificates[0].Thumbprint -ne $thumbprint -or
            @($data.OtherCertificates | Where-Object { $_ }).Count -ne 0) {
            throw 'Unexpected PFX contents.'
        }
        $importAttempted = $true
        $certificate = Import-PfxCertificate -FilePath $pfxPath -Password $password -CertStoreLocation 'Cert:\CurrentUser\My'
        if (-not $certificate.HasPrivateKey -or $certificate.Thumbprint -ne $thumbprint) {
            throw 'The expected signing key is missing.'
        }
    }
    catch {
        throw 'Could not load the expected signing certificate and private key from the configured secrets.'
    }
    finally {
        $pfxBase64 = $null
        if ($null -ne $keyBytes) { [Array]::Clear($keyBytes, 0, $keyBytes.Length) }
        $password.Dispose()
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Recurse -Force }
    }

    if ($needsTrust) {
        # CurrentUser Root can show a Windows confirmation dialog. The hosted
        # Windows runner can update LocalMachine Root without interaction.
        Write-Host 'Temporarily trusting the public signing certificate on the Windows runner.'
        $publicCertificate = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new(
            $certificate.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert))
        $store = [System.Security.Cryptography.X509Certificates.X509Store]::new('Root', 'LocalMachine')
        try {
            $store.Open('ReadWrite')
            $trustAttempted = $true
            $store.Add($publicCertificate)
        }
        finally {
            $store.Dispose()
            $publicCertificate.Dispose()
        }
    }

    foreach ($file in $targets) {
        Write-Host "Signing $($file.Name) with a DigiCert RFC 3161 timestamp."
        & $signTool sign /s My /sha1 $thumbprint /fd SHA256 /tr 'http://timestamp.digicert.com' /td SHA256 $file.FullName
        if ($LASTEXITCODE -ne 0) { throw "SignTool failed for $($file.Name)." }

        $signature = Get-AuthenticodeSignature -LiteralPath $file.FullName
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Thumbprint -ne $thumbprint -or
            -not $signature.TimeStamperCertificate) {
            throw "Signature verification failed for $($file.Name) (status: $($signature.Status))."
        }
        Write-Host "Verified $($file.Name): Valid, signer $thumbprint, timestamp present."
        $verified += "- $($file.Name) — Authenticode Valid, thumbprint $thumbprint, RFC 3161 timestamp present."
    }
}
finally {
    try {
        if ($trustAttempted -and (Test-Path -LiteralPath $rootPath)) {
            Remove-Item -LiteralPath $rootPath -Force
        }
    }
    finally {
        if ($importAttempted -and (Test-Path -LiteralPath $personalPath)) {
            Remove-Item -LiteralPath $personalPath -DeleteKey -Force
        }
    }
}

if ($env:GITHUB_STEP_SUMMARY) {
    @('### Windows signature verification', '') + $verified |
        Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY -Encoding utf8
}

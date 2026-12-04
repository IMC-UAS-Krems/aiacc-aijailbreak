# Bootstrap the game and its dashboards in an existing Minikube profile.
[CmdletBinding()]
param(
    [Alias('Profile')][string]$ClusterProfile = 'minikube',
    [string]$Image
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$target = @("--context=$ClusterProfile", '--namespace=default')
$gameManifest = Join-Path $root 'k8s/game.yaml'

function Assert-Kubectl([string]$Operation) {
    if ($LASTEXITCODE -ne 0) { throw "$Operation failed (kubectl exit $LASTEXITCODE)." }
}

function Initialize-Secret([string]$Name, [string]$Key) {
    $existing = kubectl @target get secret $Name --ignore-not-found -o name
    Assert-Kubectl "Check $Name"
    if ($existing) { return }

    $bytes = New-Object byte[] 32
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    $secret = @{
        apiVersion = 'v1'
        kind = 'Secret'
        metadata = @{ name = $Name }
        type = 'Opaque'
        stringData = @{ $Key = [Convert]::ToBase64String($bytes) }
    }
    # Pass the generated credential on stdin, outside process arguments and files.
    $secret | ConvertTo-Json -Depth 5 -Compress | kubectl @target create -f -
    Assert-Kubectl "Create $Name"
}

Initialize-Secret 'robin-session' 'signing-key'
Initialize-Secret 'robin-grafana-admin' 'password'

$signal = kubectl @target get configmap robin-carbon-signal --ignore-not-found -o name
Assert-Kubectl 'Check carbon signal'
if (!$signal) {
    kubectl @target create configmap robin-carbon-signal --from-literal=intensity=120
    Assert-Kubectl 'Seed the carbon signal'
}

$liveJson = kubectl @target get deployment robin-hoodie --ignore-not-found -o json
Assert-Kubectl 'Check game deployment'
$manifestJson = kubectl @target create --dry-run=client -f $gameManifest -o json
Assert-Kubectl 'Read game manifest'
$game = $manifestJson | ConvertFrom-Json
$container = $game.spec.template.spec.containers[0]
if ($Image) { $container.image = $Image }

if ($liveJson) {
    $live = $liveJson | ConvertFrom-Json
    $running = $live.spec.template.spec.containers | Where-Object name -eq 'robin-hoodie'
    if (!$running) { throw 'Existing Deployment has no container named robin-hoodie.' }
    # A strategic merge keeps fields owned by the watcher, controller and operator.
    if (!$Image) { $container.PSObject.Properties.Remove('image') }
    $game.spec.PSObject.Properties.Remove('replicas')
    $existingSettings = @($running.env | ForEach-Object { $_.name })
    $container.env = @($container.env | Where-Object {
        $_.name -notin @('ROBIN_MODEL_BASE_URL', 'ROBIN_SECRET_KEY') -or $_.name -notin $existingSettings
    })
    # kubectl on Windows PowerShell reads JSON reliably from a UTF-8 patch file.
    $patchFile = [IO.Path]::GetTempFileName()
    try {
        $patch = @{ spec = $game.spec } | ConvertTo-Json -Depth 50
        [IO.File]::WriteAllText($patchFile, $patch, (New-Object System.Text.UTF8Encoding($false)))
        kubectl @target patch deployment robin-hoodie --type=strategic --patch-file $patchFile
        Assert-Kubectl 'Update game deployment'
    } finally {
        Remove-Item -LiteralPath $patchFile
    }
} else {
    $game | ConvertTo-Json -Depth 50 -Compress | kubectl @target create -f -
    Assert-Kubectl 'Create game deployment'
}

kubectl @target apply -f (Join-Path $root 'k8s/game-service.yaml')
Assert-Kubectl 'Install game service'
kubectl @target apply -k (Join-Path $root 'monitoring')
Assert-Kubectl 'Install monitoring'
foreach ($deploymentName in @('robin-hoodie', 'robin-prometheus', 'robin-grafana')) {
    kubectl @target rollout status "deployment/$deploymentName" --timeout=300s
    Assert-Kubectl "Wait for $deploymentName"
}

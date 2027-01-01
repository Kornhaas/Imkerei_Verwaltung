$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:LOCALAPPDATA 'Standbuch'
[IO.Directory]::CreateDirectory($folder) | Out-Null
$file = Join-Path $folder 'server.env'
if (!(Test-Path -LiteralPath $file)) {
    $values = foreach ($key in 'DJANGO_SECRET_KEY','POSTGRES_PASSWORD') {
        $bytes = New-Object byte[] 48
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        "$key=$([Convert]::ToBase64String($bytes))"
    }
    Set-Content -LiteralPath $file -Value $values -Encoding ascii
}
docker compose --env-file $file -f "$PSScriptRoot/../compose.server.yaml" up -d --build
exit $LASTEXITCODE

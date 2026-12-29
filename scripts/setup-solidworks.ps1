[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $root
try {
    & uv sync --locked --extra solidworks
    if ($LASTEXITCODE -ne 0) { throw 'uv sync failed' }
    $command = (Resolve-Path -LiteralPath '.venv\Scripts\formweave.exe').Path
    $settings = @{ mcpServers = @{ formweave = @{ command = $command; args = @() } } }
    $destination = Join-Path $root 'artifacts'
    [void][IO.Directory]::CreateDirectory($destination)
    $file = Join-Path $destination 'formweave.mcp.json'
    [IO.File]::WriteAllText($file, ($settings | ConvertTo-Json -Depth 5), [Text.UTF8Encoding]::new($false))
    Write-Output "MCP configuration: $file"
    & $command --doctor
    if ($LASTEXITCODE -ne 0) { throw 'FormWeave diagnostics failed' }
} finally {
    Pop-Location
}

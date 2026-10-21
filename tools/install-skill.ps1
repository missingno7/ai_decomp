# Links the canonical skill into the local Codex and Claude Code skill directories.
# Uses directory junctions, so edits in this repository are live everywhere and no copy can drift.
#   powershell -File tools\install-skill.ps1              # install or verify
#   powershell -File tools\install-skill.ps1 -Uninstall   # remove the junctions only
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'

$name = 'matching-decompilation'
$source = (Resolve-Path (Join-Path $PSScriptRoot "..\skills\$name")).Path
$targets = @(
    (Join-Path $env:USERPROFILE ".codex\skills\$name"),
    (Join-Path $env:USERPROFILE ".claude\skills\$name")
)

foreach ($target in $targets) {
    $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
    $isLink = $item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
    if ($Uninstall) {
        if ($isLink) {
            $item.Delete()
            Write-Host "removed $target"
        }
        continue
    }
    if ($isLink -and ((@($item.Target) -join '') -eq $source)) {
        Write-Host "ok      $target -> $source"
        continue
    }
    if ($item) {
        Write-Warning "$target exists and is not a junction to $source; leaving it untouched"
        continue
    }
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    New-Item -ItemType Junction -Path $target -Target $source | Out-Null
    Write-Host "linked  $target -> $source"
}

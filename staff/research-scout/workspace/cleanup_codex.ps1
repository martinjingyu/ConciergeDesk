$root = 'C:\Users\LX034\Code\ConciergeDesk\staff\research-scout\workspace\_codex_repo'
if (-not (Test-Path $root)) { Write-Output 'already gone'; exit }

function Remove-Tree($dir) {
    $dirs = @(Get-ChildItem -Path $dir -Directory -ErrorAction SilentlyContinue)
    foreach ($d in $dirs) {
        $sub = @(Get-ChildItem -Path $d.FullName -File -ErrorAction SilentlyContinue)
        foreach ($f in $sub) { Remove-Item -Path $f.FullName -Force -ErrorAction SilentlyContinue }
        if (@(Get-ChildItem -Path $d.FullName -Force -ErrorAction SilentlyContinue).Count -gt 0) {
            Remove-Tree $d.FullName
        }
    }
}

Remove-Tree $root

# Finally remove the root directory itself
Remove-Item -Path $root -Force -ErrorAction SilentlyContinue

Write-Output ('exists=' + (Test-Path $root))

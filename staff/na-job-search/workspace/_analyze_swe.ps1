$content = Get-Content 'C:\Users\LX034\Code\ConciergeDesk\staff\na-job-search\workspace\_raw_swe.md' -Raw
$lines = $content -split "`n"
$companies = @()
foreach ($line in $lines) {
    if ($line -match '<strong>([^<]+)</strong>') {
        $companies += $matches[1].Trim()
    }
}
$companies | Group-Object | Sort-Object Count -Descending | ForEach-Object { Write-Output ("{0} | {1}" -f $_.Count, $_.Name) }

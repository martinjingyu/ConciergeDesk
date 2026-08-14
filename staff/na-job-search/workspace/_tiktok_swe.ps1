$lines = Get-Content 'C:\Users\LX034\Code\ConciergeDesk\staff\na-job-search\workspace\_raw_swe.md'
foreach ($line in $lines) {
    if ($line -match 'TikTok') {
        $line = $line -replace '\s+', ' '
        Write-Output $line.Trim()
    }
}

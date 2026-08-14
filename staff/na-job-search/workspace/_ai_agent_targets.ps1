$lines = Get-Content 'C:\Users\LX034\Code\ConciergeDesk\staff\na-job-search\workspace\_raw_ai.md'
foreach ($line in $lines) {
    if ($line -match 'Cotiviti|DataRobot|Modal|Nelnet|Cresta|Yotta|Mistral|Centific|Hunyuan|NTT DATA|Capital One|Cohere|Quadric|Peraton|Eragon|Egra|Agentic AI|Agentic') {
        # exclude pure TikTok lines from this view (TikTok tracked separately)
        if ($line -notmatch 'lifeattiktok') {
            $line = $line -replace '\s+', ' '
            Write-Output $line.Trim()
        }
    }
}

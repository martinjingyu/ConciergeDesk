$lines = Get-Content 'C:\Users\LX034\Code\ConciergeDesk\staff\na-job-search\workspace\_raw_ai.md'
foreach ($line in $lines) {
    if ($line -match 'Cotiviti|DataRobot|Modal|Nelnet|Scale AI|Cresta|Yotta|Mistral|Centific|Hunyuan|TikTok|Agentic|NTT DATA|Capital One|Cohere|Quadric|Peraton|Eragon|Egra') {
        $line = $line -replace '\s+', ' '
        Write-Output $line.Trim()
    }
}

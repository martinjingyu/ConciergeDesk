$lines = Get-Content 'C:\Users\LX034\Code\ConciergeDesk\staff\na-job-search\workspace\_raw_ai.md'
foreach ($line in $lines) {
    if ($line -match 'Agentic|Agent-AI|AI Agent|Autonomous Agent|LLM Agent|Multi.Agent|agent framework') {
        $line = $line -replace '\s+', ' '
        Write-Output $line.Trim()
    }
}

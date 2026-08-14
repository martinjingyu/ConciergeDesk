$ErrorActionPreference = 'SilentlyContinue'
$r = Invoke-WebRequest -Uri 'https://lifeattiktok.com/search/7667934792727906565' -UseBasicParsing -Headers @{'User-Agent'='Mozilla/5.0'}
$c = $r.Content
foreach ($kw in @('Undergraduate','Bachelor','Masters','Master','undergraduate','graduate','BS','MS','enrolled')) {
  if ($c -match [regex]::Escape($kw)) { Write-Output ('HIT:'+$kw) }
}
$i = $c.IndexOf('Agentic Systems & AI Infrastructure')
if ($i -lt 0) { $i = $c.IndexOf('Agentic') }
Write-Output ('INDEX:'+$i)
Write-Output '---SNIPPET---'
Write-Output $c.Substring($i, [Math]::Min(2500, $c.Length - $i))

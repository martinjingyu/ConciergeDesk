$ErrorActionPreference = 'SilentlyContinue'
$r = Invoke-RestMethod -Uri 'https://boards-api.greenhouse.io/v1/boards/scaleai/jobs/4703343005' -Headers @{'User-Agent'='Mozilla/5.0'}
$t = $r.content -replace '<[^>]+>',' '
$t = [System.Net.WebUtility]::HtmlDecode($t)
$t = $t -replace '\s+',' '
foreach ($kw in @('Undergraduate','Bachelor','Master','enrolled','degree','Sophomore','Junior','Senior','CS','minimum')) {
  if ($t -match [regex]::Escape($kw)) { Write-Output ('HIT:'+$kw) }
}
$k = $t.IndexOf('YOU ARE')
if ($k -lt 0) { $k = $t.IndexOf('WHO YOU ARE') }
if ($k -lt 0) { $k = 1900 }
Write-Output '---QUALIFICATIONS---'
Write-Output $t.Substring($k, [Math]::Min(1800, $t.Length - $k))

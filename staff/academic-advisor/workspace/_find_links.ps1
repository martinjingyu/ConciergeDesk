param([string]$File)
$c = Get-Content $File -Raw
$m = [regex]::Matches($c, 'href="([^"]*)"[^>]*>([^<]{0,80})')
foreach ($x in $m) {
  $h = $x.Groups[1].Value.ToLower()
  if ($h -match 'immigration|message|update|eve|fair|orient|istart|check') {
    $txt = ($x.Groups[2].Value -replace '\s+',' ').Trim()
    Write-Output ($h + "  >>  " + $txt)
  }
}

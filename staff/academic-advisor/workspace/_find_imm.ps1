param([string]$File)
$c = Get-Content $File -Raw
$m = [regex]::Matches($c, 'href="([^"]*)"[^>]*>([^<]{0,90})')
foreach ($x in $m) {
  $txt = ($x.Groups[2].Value -replace '\s+',' ').Trim()
  if ($txt -match 'on Duration|Duration of Status|Final Rule|travel restriction|H-1B and Post|webinar|Immigration Insights') {
    Write-Output ($x.Groups[1].Value + "  >>  " + $txt)
  }
}

$r = Invoke-RestMethod -Uri "https://hacker-news.firebaseio.com/v0/topstories.json?print=pretty"
$ids = $r | Select-Object -First 25
foreach ($id in $ids) {
    try {
        $j = Invoke-RestMethod -Uri "https://hacker-news.firebaseio.com/v0/item/$id.json?print=pretty"
        $out = $j.id.ToString() + " | " + $j.score + "pts | " + $j.title + " | " + $j.url
        Write-Output $out
    } catch { }
}

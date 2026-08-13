$ids = @('49274600','49276574','49272832','49273478','49280103','49279928','49280061','49280047','49269429','49270953','49280184','49272655','49275335','49274027','49269090','49272569','49270726','49272549','49279013','49274757')
foreach ($id in $ids) {
    try {
        $j = Invoke-RestMethod -Uri "https://hacker-news.firebaseio.com/v0/item/$id.json?print=pretty"
        $out = $j.id.ToString() + " | " + $j.score + "pts | " + $j.title + " | " + $j.url
        Write-Output $out
    } catch {
        Write-Output ($id + " ERROR")
    }
}

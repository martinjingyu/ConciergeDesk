2026-08-14 手动调研（Discord 公共发布专项）：
目标：生成一份 UCLA Bruin 客栈可发布的北美实习岗位 JSON。
核对方式：对候选岗位逐一访问官方页面确认仍在开放 + 提取 JD 判定 audiences。

已验证并纳入公共 JSON 的 3 条（均可核实官方 URL）：
1. TikTok - Research Engineer Intern, Agentic Systems & AI Infrastructure (Seattle, 2027 Summer) — lifeattiktok.com/search/7667934792727906565 页面 200，含 Agentic+2027，~$60/hr。audiences=masters（MS track；另有 PhD 版在 San Jose）。importance=high。
2. Scale AI - AI Builder Intern — greenhouse 4703343005 页面 200，updated 2026-08-11；JD 明确 "Currently enrolled in an undergraduate or graduate program in CS/DS/engineering" → audiences=undergraduate+masters。importance=high。
3. DataRobot - Agentic AI Intern — workday R-102729 页面 200，含 Agentic。research intern 面向研究生 → audiences=masters。importance=normal。

验证技术备注：workday/icims/lifeattiktok 均为客户端渲染，HTML 只有壳；greenhouse 有 boards-api JSON 可提取 JD。iCIMS/lifeattiktok 正文需走内部 XHR，未深挖。未纳入的候选：Cotiviti(icims,audience未证实)、Nelnet(17d)、Yotta(10d) 因 audiences 未能从官方 JD 确定/规模小，暂不进公开 JSON。

产出文件：discord-publications/2026-08-14T1614-internships.json（status=ready，已用 -Encoding UTF8 验证合法 JSON）。

The three skills leetcode-note-classification, leetcode-note-append-pattern, and leetcode-review-digest do not exist yet and need to be created as private skills when the pattern is clear.
§
LC 200. 岛屿数量 (Island Count) uses BFS/DFS flood-fill, NOT DP. Key trap: seeing a matrix doesn't mean DP is appropriate — check for optimal substructure first. The BFS template: deque + 4-direction array + mark '0' on enqueue.
§
The workspace directory structure was initialized on 2026-07-21 with 30 files across 6 categories: 模板库 (5 files), 数据结构 (9 files), 算法思想 (8 files), 动态规划 (5 files), 专题笔记 (4 files), plus root index.md.
§
User uses Python (deque in code example). Notes are written in Chinese. Each note follows format: ### LC XXX. Title [YYYY-MM-DD] with sections 我的问题/卡点, 关键思路, 题解/代码要点, 模板/套路, 要记忆的点, 复杂度.
§
The '矩阵 ≠ 一定要用 DP' cognitive trap was added to 模板库/常用写法.md with a quick decision table: 连通分量→BFS/DFS/并查集, 最短路径(无权)→BFS, 路径条数/最值→DP, 区域包围→边界DFS/BFS.
§
Grid BFS flood-fill template added to 模板库/常用写法.md: queue-based, 4-direction array [(1,0),(-1,0),(0,1),(0,-1)], mark immediately on enqueue to prevent duplicates.

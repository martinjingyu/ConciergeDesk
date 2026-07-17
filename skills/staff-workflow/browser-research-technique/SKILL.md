---
name: browser-research-technique
description: 用浏览器做网络调研的通用技巧——tab/折叠面板内容处理、ref 失效规避、多源交叉验证、及时压缩笔记避免上下文膨胀。任何需要上网查资料的 staff 都适用（求职公司信息、旅行目的地、时尚趋势、学术方向……），不绑定具体领域。
---

# 浏览器调研技巧

## 何时使用

任何需要用 `browser_navigate`/`browser_click`/`google_search` 等工具在网上查具体信息的场景——不管查的是公司招聘信息、旅行目的地、行业趋势还是学术资料，机制都是一样的。

## 核心流程

```
1. 优先用 browser_navigate（不是 terminal/curl）——能处理 JS 渲染的页面
2. 页面内容不全 → browser_scroll + 重新 browser_snapshot
3. 拿到关键信息 → 立即 save_research_notes 压缩（不要等攒了一堆再压缩）
4. 同一个关键事实至少从两个独立来源验证，再当作确定的结论写进报告
```

## Tab / 折叠面板内容处理

很多页面用 tab 面板或 accordion 展示内容（概览/详情/评价分开几个 tab），初次 `browser_navigate` 的 snapshot 可能只显示第一个 tab 的内容，或者关键内容根本没显示：

1. 先 `browser_scroll(direction="down")` —— 有些内容是懒加载的，滚动能触发
2. 再 `browser_snapshot()` —— full mode 的 snapshot 经常能揭示滚动后才渲染出的内容
3. 还是没有 → 尝试点开具体的 tab 按钮 `browser_click(ref="...")`，点完再 snapshot 一次

## Ref 失效规避

**永远在 `browser_click` 之前先 `browser_snapshot`**，不要复用上一次 navigate/click 之前拿到的 ref——页面一变化，旧的 ref（如 `@e5`）就失效了，用失效的 ref 点击会直接报错或点到错误元素。

## 信息源优先级

- **优先官方一手来源**（公司官网、学校官网、机构官方页面），而不是聚合类第三方网站——聚合网站信息经常滞后或不准确
- 同一个具体事实（价格、日期、招生要求……）**至少两个独立来源交叉验证**后才当成确定的结论写进最终报告；只有一个来源、且是聚合类网站时，在报告里注明"未经二次验证"
- 中国大陆的机构网站结构经常调整（比如院系合并/更名），不要凭记忆假设 URL 或路径，先从主站确认当前结构再往下钻

## 及时压缩，避免上下文膨胀

每完成一轮浏览器/PDF 读取、拿到有用信息后，立即用 `save_research_notes` 把关键发现压缩成简洁要点——不要把好几轮的原始页面快照都堆在上下文里再一起处理，那样很快会把上下文挤爆，也会让你自己更难聚焦在真正有用的信息上。

## 相关 skill

- `fact-verification-no-fabrication`：查不到确切信息时怎么办（不要编）
- `workspace-index-maintenance`：查到的信息最终怎么落地存档

# 内置函数与 API

> 记录 Python / Java 标准库中不熟悉或容易忘记的函数、类和方法。
> 包括：collections, heapq, bisect, itertools, math, functools 等。
> 最后更新时间：2026-07-23（追加 bisect 说明）

## 使用方法

```
### 函数/类名 [YYYY-MM-DD]

**所属模块：** 
**功能：** 
**常用用法：** 代码示例
**注意：** 
```

---

*（尚无笔记，等待靖禺分享后追加）*

### bisect — 二分查找模块 [2026-07-23]

**所属模块：** `bisect`（Python 标准库，无需安装）

**功能：** 在有序列表中执行二分查找，定位插入位置。

**常用用法：**
```python
import bisect

arr = [0, 2, 5, 8, 10]

# bisect_left: 返回插入位置（左边），如果存在则返回其左侧位置
pos = bisect.bisect_left(arr, 5)   # → 2（arr[2] == 5，左侧插入）
pos = bisect.bisect_left(arr, 6)   # → 3（插入到 5 和 8 之间）

# bisect_right: 返回插入位置（右边），如果存在则返回其右侧位置
pos = bisect.bisect_right(arr, 5)  # → 3（arr[2] == 5，右侧插入）

# insort: 直接插入（不常用），会修改原数组
bisect.insort(arr, 6)

# 常用场景：在排好序的区间列表中找到第一个 >= x 的索引
# 比如 zero_segs 按 start 排序，找第一个 start >= li 的区间：
segs = [(0, 2, 3), (4, 6, 3), (8, 9, 2)]
starts = [s for s, e, l in segs]
idx = bisect.bisect_left(starts, li)
# idx 就是第一个 start >= li 的区间索引
```

**注意：**
- `bisect_left` vs `bisect_right`：当元素存在时，left 是元素本身位置，right 是元素右侧位置
- 如果 arr 是降序的，不能直接用 bisect，需要反转或自己实现二分
- 时间复杂度 O(log N)，非常快

---

# 试跑输入与派件

每份 `diagnose` 文档标记 `run`、`rack`、`generation`、`profile`。`pairs` 各项的 `block` 指同一张源的复跑身份。`order` 为 `LN` 或 `NL`，L 为兼容解码器，N 为候选。`ticks` 按实际运行顺序列两个非负整数。`null` 表示该方向未取得完整计数。重送、落单与同向冲突可在 `inspect` 中查看。`evidence` 可读回归档的原输入及看板。

启动一个工作窗后便可加入同一窗口的作业。输入 `pixels` 是行优先的 2×2 灰度四元组，每值 0–255。正常路径作 2×2 均值后取整，候选路径使用左上采样，二者均输出可读的单像素 PGM。作业实发分别扣预留 5 或 3 工作单位，恢复成功的旧作业请求可以拿回原凭证。台账的工作单位用于估算当班吞吐，试跑 CPU 计数来自独立计量。

| 动作 | 数据 | 可观察结果 |
|---|---|---|
| `start` | `window`, `rack`, `budget` | 开一个当班窗口，主机代起于 1 |
| `adopt` | `window`, `evidence` | 为窗口选一份候选试跑 |
| `enqueue` | `window`, `job`, `profile`, `pixels` | 保存待办和当前主机代 |
| `deliver` / `artifact` | `window`, `job` | 实际出件或读取既有出件 |
| `restart` | `window` | 主机进入下一代，保留作业与原始窗额度 |
| `pending` / `overview` | `window` | 待发及已扣 CPU 工作量 |
| `export` / `verify` | `path`，导出另给 `window`、`job` | 写出真实 PGM 或在无台账条件核验 |

HTTP 的读取动作在查询串给参数，写操作用 JSON 请求体。`/routes` 提供可调用方法。`bench` 和 `fuzz` 只使用内置试跑组合，无需网络或图像库。

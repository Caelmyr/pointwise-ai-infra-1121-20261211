# 工作站数据流

农场基础输出是一张可读取的 PGM 缩略图。窗口划定输入与 CPU 配额。切换解码器由归档证据和窗口状态共同影响，历史产品需追溯当时实际版本及证据。

| 模块 | 职责 | 入口 |
|---|---|---|
| measurements | 解码、整理复跑方向及缺口 | inspect |
| crossover | 有理数汇总与原始块对照 | diagnose |
| queueing | 开窗、选择路径、实际发放及重启 | start / deliver |
| rendering | 灰度渲染、规范文件及对照 | compare-render |
| journal | 原子事务、检查点及图像导出 | events / export |
| exercise | 测试资料、吞吐与回放 | demo / bench / fuzz |
| interface | CLI、HTTP 共用调度 | serve |

试跑看板以解码器名为键收集测量并给出有理数均值及概要。方向、时间、块和主机代原始记录保留在诊断存档。工作窗的配额基于发出的可重读产物收费，失败不发布台账。凭证及出件由同一个进程间锁保护，在同目录提交工作窗 JSON。导出以 PGM 为交付格式，采样值和散列供离线对账。

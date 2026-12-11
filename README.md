# PixRelay 缩略图工作站

依赖为 Python 3.11 标准库。在项目根目录运行下列命令。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src pytest -q
export PYTHONPATH=src
python3 -m pixrelay --db /tmp/pixrelay-demo.json demo
python3 -m pixrelay bench '{"blocks":120,"runs":10}'
python3 -m pixrelay fuzz '{"blocks":12,"runs":10}'
```

`pytest` 可用在预装了该测试运行器的环境。工作站从两次连续解码的 CPU 计数生成看板，对一批待处理的源像素进行实际渲染。正常路径可读回 PGM、主机代、规格和已扣的 CPU 额度。

```bash
export PYTHONPATH=src
python3 -m pixrelay --db /tmp/pixrelay-morning.json diagnose @examples/replay-initial.json
python3 -m pixrelay --db /tmp/pixrelay-morning.json start '{"window":"morning","rack":"r1","budget":11}'
python3 -m pixrelay --db /tmp/pixrelay-morning.json enqueue @examples/queue-one.json
python3 -m pixrelay --db /tmp/pixrelay-morning.json deliver '{"window":"morning","job":"t1"}'
python3 -m pixrelay --db /tmp/pixrelay-morning.json export '{"window":"morning","job":"t1","path":"/tmp/thumb-t1.pgm"}'
python3 -m pixrelay verify '{"path":"/tmp/thumb-t1.pgm"}'
```

`inspect` 给出当前平均值和原始顺序覆盖，`status` 看派件窗口，`events` 按事务追踪历史。详细输入和各动作说明见 [操作规范](docs/SPEC.md) 与 [数据设计](docs/DESIGN.md)。

## 本地 HTTP

```bash
PYTHONPATH=src python3 -m pixrelay --db /tmp/pixrelay-morning.json serve
curl -fsS http://127.0.0.1:22980/healthz
curl -fsS http://127.0.0.1:22980/routes
```

本地 CLI 和 HTTP 从同一日志读取。

## 可选容器运行

```bash
docker compose up -d --build
docker compose down
```

# 原理图渲染产物

本目录全部是**生成物**，不要手改。

| 文件 | 说明 |
| --- | --- |
| `power-module.svg` | 矢量图，来源 `hardware/power-module.kicad_sch` |
| `power-module.pdf` | A4 单页，评审/打印用 |
| `power-module.png` | 220dpi 位图，贴文档和聊天用 |

重新生成：

```bash
bash scripts/render_power_module.sh
```

完整链路（改设计 → 验算 → 出图）：

```bash
python3 scripts/gen_power_module.py          # 重新生成硬件/power-module.kicad_sch
kicad-cli sch erc --severity-all hardware/power-module.kicad_sch   # 应为 0 错误 0 警告
bash scripts/render_power_module.sh          # 刷新本目录三份产物
```

#!/usr/bin/env bash
# 把 hardware/power-module.kicad_sch 渲染到 hardware/render/。
# 产物：power-module.svg（矢量）、power-module.pdf（A4，打印/评审）、power-module.png（220dpi 位图）。
# 用法：bash scripts/render_power_module.sh
set -euo pipefail
cd "$(dirname "$0")/.."

SRC="hardware/power-module.kicad_sch"
OUT="hardware/render"

[ -f "$SRC" ] || { echo "找不到 $SRC" >&2; exit 1; }
mkdir -p "$OUT"

# 注意：svg 的 -o 收目录，pdf 的 -o 收文件名，两者不一致
kicad-cli sch export svg -o "$OUT" "$SRC"
kicad-cli sch export pdf -o "$OUT/power-module.pdf" "$SRC"

# SVG 头部嵌了生成时间戳，抹平后重跑不会产生无意义的 git diff
sed -i -E 's/(SVG Image created as power-module\.svg date )[0-9T:.-]+/\1omitted/' \
    "$OUT/power-module.svg"

# PDF 的 /CreationDate 同理：换成等长字符串原地替换，字节数不变所以 xref 不受影响
sed -i -E 's#/CreationDate \(D:[0-9]{4}:[0-9]{2}:[0-9]{2}:[0-9]{2}:[0-9]{2}:[0-9]{2}\)#/CreationDate (D:2000:01:01T00:00:00)#' \
    "$OUT/power-module.pdf"

rsvg-convert -d 220 -p 220 -b white -o "$OUT/power-module.png" "$OUT/power-module.svg"

echo "已生成："
ls -l "$OUT"/power-module.{svg,pdf,png} | awk '{print "  " $9 "  " $5 " 字节"}'

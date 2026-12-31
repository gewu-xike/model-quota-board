#!/usr/bin/env bash
# 启动额度看板（后台、无窗口）。不写死任何路径：
# 1) 优先用安装时记录的 python 路径（同目录下 python_path.txt）
# 2) 否则从 PATH 里找 pythonw / python3 / python
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY=""
if [ -f "$DIR/python_path.txt" ]; then
  PY="$(tr -d '\r\n' < "$DIR/python_path.txt" 2>/dev/null)"
fi
if [ -z "$PY" ]; then
  for c in pythonw python3 python; do
    PY="$(command -v "$c" 2>/dev/null)" && [ -n "$PY" ] && break
  done
fi
[ -z "$PY" ] && exit 0
nohup "$PY" "$DIR/dashboard.py" --autostart >/dev/null 2>&1 &
exit 0

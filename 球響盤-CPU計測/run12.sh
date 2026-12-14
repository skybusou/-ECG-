#!/bin/bash
# 追補12 計測ドライバ: 第2章・連打 (通常/アブレーション/強化) の計測。
# 完了済みチャンク (JSON あり) を飛ばして再開できる。
cd ~/workspace/kyukyoban-cpu || exit 1
mkdir -p eval12-out
while IFS= read -r line; do
  json=$(echo "$line" | awk '{print $7}')
  [ -f "$json" ] || echo "$line"
done < cmds12.txt > cmds12-missing.txt
echo "missing chunks: $(wc -l < cmds12-missing.txt)"
xargs -a cmds12-missing.txt -P 3 -I CMD sh -c CMD
echo "ALL CHUNKS DONE: $(ls eval12-out/*.json 2>/dev/null | wc -l)"

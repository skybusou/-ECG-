#!/bin/bash
# 追補10 計測ドライバ: 完了済みチャンク (JSON あり) を飛ばして再開できる。
cd ~/workspace/kyukyoban-cpu || exit 1
while IFS= read -r line; do
  json=$(echo "$line" | awk '{print $10}')
  [ -f "$json" ] || echo "$line"
done < cmds10.txt > cmds10-missing.txt
echo "missing chunks: $(wc -l < cmds10-missing.txt)"
xargs -a cmds10-missing.txt -P 2 -I CMD sh -c CMD
echo "ALL CHUNKS DONE: $(ls eval10-out/*.json | wc -l)"

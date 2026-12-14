#!/bin/bash
# 追補11 計測ドライバ: 最終章・奈落のみ再計測 (追補10と同じ設計・同じシード)。
# 完了済みチャンク (JSON あり) を飛ばして再開できる。
cd ~/workspace/kyukyoban-cpu || exit 1
mkdir -p eval11-out
while IFS= read -r line; do
  json=$(echo "$line" | awk '{print $10}')
  [ -f "$json" ] || echo "$line"
done < cmds11.txt > cmds11-missing.txt
echo "missing chunks: $(wc -l < cmds11-missing.txt)"
xargs -a cmds11-missing.txt -P 3 -I CMD sh -c CMD
echo "ALL CHUNKS DONE: $(ls eval11-out/*.json 2>/dev/null | wc -l)"

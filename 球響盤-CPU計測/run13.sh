#!/bin/bash
# 追補13 計測ドライバ: 最終章・奈落のみ再計測 (追補10と同じ設計・同じシード)。
# 完了済みチャンク (JSON あり) を飛ばして再開できる。
cd ~/workspace/kyukyoban-cpu || exit 1
mkdir -p eval13-out
while IFS= read -r line; do
  json=$(echo "$line" | awk '{print $10}')
  [ -f "$json" ] || echo "$line"
done < cmds13.txt > cmds13-missing.txt
echo "missing chunks: $(wc -l < cmds13-missing.txt)"
xargs -a cmds13-missing.txt -P 3 -I CMD sh -c CMD
echo "ALL CHUNKS DONE: $(ls eval13-out/*.json 2>/dev/null | wc -l)"

#!/bin/bash
# 追補8 計測の再開用ドライバ: 既にJSONが存在するチャンクを除いて実行する。
cd ~/workspace/kyukyoban-cpu || exit 1
: > cmds8-rest.txt
while IFS= read -r cmd; do
  out=$(echo "$cmd" | awk '{print $8}')
  [ -f "$out" ] || echo "$cmd" >> cmds8-rest.txt
done < cmds8.txt
echo "remaining chunks: $(wc -l < cmds8-rest.txt)"
xargs -a cmds8-rest.txt -P 4 -I CMD sh -c 'CMD'
echo REST_DONE
for L in 500 750 1000 1250 1500; do echo "$L: $(ls eval8-out-$L/*.json 2>/dev/null | wc -l)"; done

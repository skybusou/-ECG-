#!/bin/bash
# 追補8: 閾値5条件 (500/750/1000/1250/1500) × eval7と同規模のチャンク一覧を生成する。
# 方向乱数シードは 20261213 基点に固定: A集合 = 20261213+i, B集合 = 20262213+i (i=0..99)。
# self は A のみ (追補7と同じ), ablate は A+B。
cd ~/workspace/kyukyoban-cpu || exit 1
: > cmds8.txt
for L in 500 750 1000 1250 1500; do
  mkdir -p "eval8-out-$L"
  for rep in strong defense claw combo; do
    for st in 0 25 50 75; do
      echo "node eval8.js self $rep 20261213 $st 25 eval8-out-$L/self-$rep-A-$st.json $L > eval8-out-$L/self-$rep-A-$st.log 2>&1" >> cmds8.txt
      echo "node eval8.js ablate $rep 20261213 $st 25 eval8-out-$L/ablate-$rep-A-$st.json $L > eval8-out-$L/ablate-$rep-A-$st.log 2>&1" >> cmds8.txt
      echo "node eval8.js ablate $rep 20262213 $st 25 eval8-out-$L/ablate-$rep-B-$st.json $L > eval8-out-$L/ablate-$rep-B-$st.log 2>&1" >> cmds8.txt
    done
  done
done
wc -l cmds8.txt

import json, statistics, math, pathlib
base = pathlib.Path.home()/"workspace/proactivity"
new = json.loads((base/"球響盤-ver5-タスク2発射位置計測2-out.json").read_text())
old = json.loads((base/"球響盤-ver5-タスク2発射位置計測-out.json").read_text())

def summ(rows):
    e=[r["entered"] for r in rows]
    dist=[e.count(k) for k in range(5)]
    first=[r["firstEnter"] for r in rows if r["firstEnter"] is not None]
    stop=[r["endT"] for r in rows if r["endReason"]=="allStopped"]
    return dict(mean=statistics.mean(e), sd=statistics.pstdev(e), dist=dist,
        ge=[sum(1 for v in e if v>=k) for k in range(1,5)],
        first_med=statistics.median(first) if first else None,
        stop_med=statistics.median(stop) if stop else None, stopped=len(stop),
        green=sum(r["enteredGreen"] for r in rows)/len(rows),
        red=sum(r["enteredRed"] for r in rows)/len(rows),
        by60=sum(sum(1 for t in r["enterTimes"] if t<=60) for r in rows)/len(rows))

allrows=[r for p in new for r in p["rows"]]
print("ALL new", summ(allrows))
oldrows=[r for p in old for r in p["rows"]]
print("ALL old", summ(oldrows))
for p,q in zip(new,old):
    s=summ(p["rows"]); so=summ(q["rows"])
    byball=[sum(r["enteredByBall"][i] for r in p["rows"]) for i in range(4)]
    print(f"{p['name']} target=({p['x']},{p['y']}) placed=({p['rows'][0]['placedX']},{p['rows'][0]['placedY']}) "
          f"mean={s['mean']:.2f}±{s['sd']:.2f} (old {so['mean']:.2f}) dist={s['dist']} ge={s['ge']} "
          f"firstMed={s['first_med']} stopMed={s['stop_med']} stopped={s['stopped']}/100 "
          f"G={s['green']:.2f} R={s['red']:.2f} by60={s['by60']:.2f} byBall%={byball}")
# paired differences vs best
means=[statistics.mean([r["entered"] for r in p["rows"]]) for p in new]
best=max(range(len(new)), key=lambda i: means[i])
print("best", new[best]["name"], means[best])
for i,p in enumerate(new):
    if i==best: continue
    d=[a["entered"]-b["entered"] for a,b in zip(new[best]["rows"], p["rows"])]
    se=statistics.pstdev(d)/math.sqrt(len(d))
    print(f"paired best-{p['name']}: {statistics.mean(d):.2f} ± SE {se:.2f}")
# half split ranks
for label, idx in [("even", range(0,100,2)), ("odd", range(1,100,2))]:
    ms=[(statistics.mean([p["rows"][i]["entered"] for i in idx]), p["name"]) for p in new]
    print(label, sorted(ms, reverse=True))

#!/usr/bin/env python3
"""クラブイーグル麻生 カバネリ海門決戦: eagle/eagle_kabaneri.csv から eagle.json(サイト用)を作る。
使い方: python3 tools/build_data_eagle.py   (リポジトリのルートで実行。pandas と scikit-learn が必要)

狙い度(検証は ml/ と README を参照)
  土台 = 1年表スコア順位 + 0.5×前日差枚1位の隣 + 0.5×前日ボーナス回数の少なさ順位
       + 0.5×直近5日に+1500枚超の日あり + 0.5×直近5日の平均回転数の少なさ順位   (2026-11-23 追加)
  1〜3台用(v3) = 勾配ブースティングの予測順位 + 土台
  5台以上用(v4) = 土台 − 0.5×前日+1000枚超   (2026-11-23 追加)
前日+3000枚超の台は候補から外す。
"""
import json, sys, pathlib, statistics as st, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import picker_eagle as p
from eagle_feat import load, build, LAY
from sklearn.ensemble import HistGradientBoostingRegressor as HGR

CSV = ROOT / "eagle/eagle_kabaneri.csv"
EXCLUDE_PREV = 3000
df = load(CSV)
cur = df[df.date >= LAY]
asof = cur.date.max()
units_now = sorted(cur[cur.date == asof].machine.unique())
nxt = asof + pd.Timedelta(days=1)
df2 = pd.concat([df, pd.DataFrame({"date": nxt, "machine": units_now, "diff": np.nan, "games": np.nan, "bb": np.nan, "rb": np.nan, "bona": np.nan})], ignore_index=True)
X = build(df2, keep_next=True)
FE = [c for c in X.columns if c not in ("date", "machine", "y", "yrel", "layout", "n1500_5", "gm5")]  # 新特徴はGBMに入れない(入れると検証で悪化)
tr = X[(X.date < nxt) & X.y.notna() & X.d1.notna()]
gbm = HGR(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=1.0, random_state=0)
gbm.fit(tr[FE], tr.yrel.clip(-8000, 12000))
te = X[X.date == nxt].set_index("machine")

# 1年表スコア(picker_eagle の表と同じ当てはめ)
data = {}
for r in cur.itertuples():
    g = None if pd.isna(r.games) else int(r.games)
    data.setdefault(r.date.date(), {})[str(r.machine)] = dict(g=g, diff=int(r.diff))
hist = p.contiguous(sorted(data))
ts, why = p.table_score(data, hist)
U = [str(u) for u in units_now]
pr = lambda s: s.rank(pct=True)
tab = pr(pd.Series({u: ts[str(u)] for u in units_now}))
nb = te.nb_best1.reindex(units_now).fillna(0)
bw = 1 - te.b1_r.reindex(units_now).fillna(.5)
g = pr(pd.Series(gbm.predict(te.loc[units_now, FE]), index=units_now))
n15 = (te.n1500_5.reindex(units_now).fillna(0) > 0).astype(float)
lowg = 1 - pr(te.gm5.reindex(units_now)).fillna(.5)
base = tab + .5 * nb + .5 * bw + .5 * n15 + .5 * lowg
v3 = g + base
v4 = base - .5 * (te.d1.reindex(units_now) > 1000).astype(float)
prevd = te.d1.reindex(units_now)
# 手入力メモ(eagle/notes.json): メモの日付がデータの最終日以降なら候補から外す
NOTES = json.loads((ROOT / "eagle/notes.json").read_text(encoding="utf-8"))
note = {}
for d_, m_ in NOTES.items():
    if d_.startswith("_") or pd.Timestamp(d_) < asof: continue
    for u_, t_ in m_.items(): note[int(u_)] = t_
ex = [u for u in units_now if prevd[u] > EXCLUDE_PREV or u in note]
# 直近5日に+3000枚超の日がある台(除外はしない。検証で除外すると成績が下がったため印だけ)
mx5 = cur[cur.date > asof - pd.Timedelta(days=5)].groupby("machine")["diff"].max()
r3 = [u for u in v3.sort_values(ascending=False).index if u not in ex]
r4 = [u for u in v4.sort_values(ascending=False).index if u not in ex]

# 祝日(日の強さの参考): 全期間(旧配置含む)の全台平均差枚
import holidays as _h
jp = _h.Japan(years=[2025, 2026, 2027])
HOL = {str(d): n for d, n in sorted(jp.items()) if pd.Timestamp(d) > asof - pd.Timedelta(days=1) and pd.Timestamp(d) <= asof + pd.Timedelta(days=120)}
dayavg = df.groupby("date")["diff"].mean()
kind = pd.Series(["祝日" if d in jp else ("土日" if d.dayofweek >= 5 else "平日") for d in dayavg.index], index=dayavg.index)
HSTAT = {k: {"mean": round(float(dayavg[kind == k].mean())), "median": round(float(dayavg[kind == k].median())), "n": int((kind == k).sum())} for k in ("祝日", "土日", "平日")}
days = sorted(cur.date.unique())
piv = lambda k: cur.pivot(index="date", columns="machine", values=k).reindex(days)
BO = piv("bb").fillna(0) + piv("rb").fillna(0)  # ボーナス回数(BB+RB)。両方空の日は空
BO = BO.where(piv("bb").notna() | piv("rb").notna())
D, G, B = piv("diff"), piv("games"), piv("bona")
out = {
  "hall": "eagle",
  "asof": str(asof.date()),
  "days": [str(pd.Timestamp(d).date()) for d in days],
  "dayAvg": [round(v) for v in D.mean(axis=1)],
  "columns": [[u for u in U if int(u) <= 56], [u for u in U if int(u) >= 57][::-1]],  # 46〜56 と 57〜68 は別の島。各列は中央通路側から順(46〜56は46が、57〜68は68が中央通路側)
  "excludeThreshold": EXCLUDE_PREV,
  "candidates": len(r3),
  "holidays": HOL,
  "holStats": HSTAT,
  "units": {}
}
for u in units_now:
    m, pl = p.streaks(data, hist, str(u))
    out["units"][str(u)] = {
      "v3": round(float(v3[u]), 3), "rank3": (r3.index(u) + 1) if u in r3 else None,
      "v4": round(float(v4[u]), 3), "rank4": (r4.index(u) + 1) if u in r4 else None,
      "excluded": u in ex, "table": round(ts[str(u)], 1), "g7": round(float(te.g7m.get(u, np.nan))) if not np.isnan(te.g7m.get(u, np.nan)) else 0,
      "minus": m, "plus": pl, "nbBest1": bool(nb[u]), "bona1": None if pd.isna(B[u].iloc[-1]) else int(B[u].iloc[-1]),
      "exReason": note.get(u) or (f"前日{int(prevd[u]):+d}" if u in ex else None), "big5": bool(mx5.get(u, 0) > 3000), "max5": int(mx5.get(u, 0)),
      "ai": round(float(g[u]), 3), "had1500": bool(n15[u]), "g5": None if pd.isna(te.gm5.get(u)) else round(float(te.gm5[u])),
      "why": [[n, r] for n, r in why[str(u)]],
      "diff": [None if pd.isna(x) else int(x) for x in D[u]],
      "g": [None if pd.isna(x) else int(x) for x in G[u]],
      "bo": [None if pd.isna(x) else int(x) for x in BO[u]],
    }
# 過去日の推奨(ウォークフォワード: その日より前のデータだけで学習・順位付け。14日ごとに学習し直す)
past = []; model = None; last = None
for t in sorted(cur.date.unique()):
    tr_ = X[(X.date < t) & X.y.notna() & X.d1.notna()]
    if tr_.date.nunique() < 40: continue
    prior = [d for d in sorted(data) if pd.Timestamp(d) < t]
    if len(prior) < 3: continue
    h = p.contiguous(prior)
    if (t - pd.Timestamp(h[0])).days > 7: continue
    if model is None or (t - last).days >= 14:
        model = HGR(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=1.0, random_state=0).fit(tr_[FE], tr_.yrel.clip(-8000, 12000)); last = t
    td = X[X.date == t].set_index("machine")
    us = [u for u in td.index if not (td.d1[u] > EXCLUDE_PREV)]
    if len(us) < 5: continue
    tsd, _ = p.table_score(data, h)
    T_ = pr(pd.Series({u: tsd.get(str(u), p.BASE) for u in td.index}))
    b_ = T_ + .5 * td.nb_best1.fillna(0) + .5 * (1 - td.b1_r.fillna(.5)) + .5 * (td.n1500_5.fillna(0) > 0) + .5 * (1 - pr(td.gm5).fillna(.5))
    g_ = pr(pd.Series(model.predict(td[FE]), index=td.index))
    s3 = (g_ + b_)[us].sort_values(ascending=False); s4 = (b_ - .5 * (td.d1 > 1000).astype(float))[us].sort_values(ascending=False)
    past.append({"d": str(t.date()), "r3": [str(u) for u in s3.index[:5]], "r4": [str(u) for u in s4.index[:5]]})
out["past"] = past
(ROOT / "eagle.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("eagle.json を更新:", out["asof"], f"{len(days)}日 / {len(U)}台")
print("1〜3台用 上位5:", r3[:5], " 5台以上用 上位5:", r4[:5], " 除外:", [int(u) for u in ex])

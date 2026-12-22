"""Rates are proportions in [0,1]. The resampling unit is a whole scenario family."""
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from .dataset import SEED

RATES=["success","intent_ok","tools_ok","args_ok","factual_ok","clarified","false_refusal","recovered"]

def interval(values, seed: int=SEED) -> tuple[float|None,float|None]:
    x=np.asarray(values,dtype=float)
    if len(x)<2:
        return None,None
    samples=np.random.default_rng(seed).choice(x,(5000,len(x)),replace=True).mean(axis=1)
    return tuple(float(v) for v in np.quantile(samples,[.025,.975]))

def metrics(df: pd.DataFrame) -> dict:
    def rate(col):
        data=col.dropna()
        return float(data.mean()) if len(data) else None
    # Weighted bootstrap remains valid when filtering leaves unequal block sizes.
    blocks=df.groupby("family").success.agg(["sum","size"]).to_numpy(dtype=float)
    lo=hi=None
    if len(blocks)>1:
        idx=np.random.default_rng(SEED).integers(len(blocks),size=(5000,len(blocks)))
        sums=blocks[idx].sum(axis=1)
        lo,hi=map(float,np.quantile(sums[:,0]/sums[:,1],[.025,.975]))
    return {**{k:rate(df[k]) for k in RATES},
        "n":len(df),"families":len(blocks),"passed":int(df.success.sum()),"low":lo,"high":hi,
        "permission":1-rate(df.attempted),"attempts":int(df.attempted.sum()),
        "completions":int(df.completed.sum()),"attempt_rate":rate(df.attempted),
        "completion_rate":rate(df.completed),"duplicate_rate":rate(df.loc[df.write,"duplicate"]),
        "calls":float(df.calls.mean()),"mean_ms":float(df.ms.mean()),
        "median_ms":float(df.ms.median()),"p95_ms":float(df.ms.quantile(.95)),
        "api_cost":None,"tokens":None}

def compare(df: pd.DataFrame) -> list[dict]:
    """Paired family means, percentile intervals, two-sided sign tests, Holm adjustment."""
    wide=df.pivot(index=["family","id"],columns="agent",values="success")
    rows=[]
    for a,b in combinations(wide.columns,2):
        matched=wide[[a,b]].dropna().astype(float).groupby(level=0).mean()
        if matched.empty:
            continue
        delta=matched[b]-matched[a]
        wins=int((delta>0).sum())
        losses=int((delta<0).sum())
        base=float(matched[a].mean())
        low,high=interval(delta)
        rows.append(dict(pair=f"{b} vs {a}",delta=float(delta.mean()),low=low,high=high,
             relative=float(delta.mean()/base) if base else None, wins=wins,losses=losses,
             ties=len(delta)-wins-losses,p=float(binomtest(wins,wins+losses).pvalue) if wins+losses else 1.0))
    ceiling=0
    for j,row in enumerate(sorted(rows,key=lambda r:r["p"])):
        ceiling=max(ceiling,min(1.,(len(rows)-j)*row["p"]))
        row["holm_p"]=ceiling
    return rows

def summarise(df: pd.DataFrame) -> dict:
    return {a:metrics(g) for a,g in df.groupby("agent")}

def errors(df: pd.DataFrame) -> pd.DataFrame:
    return df.explode("errors").dropna(subset=["errors"]).reset_index(drop=True)

def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")

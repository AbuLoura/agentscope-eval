"""Run a balanced, reproducible comparison with separately timed policy calls."""
import hashlib
import logging
import platform
import random
import sys
import os
from datetime import datetime, timezone
from importlib.metadata import version
import pandas as pd
from .dataset import generate, save_dataset, SEED, ROOT
from .policies import execute, POLICIES
from .evaluator import score
from .analysis import csv_bytes, compare, summarise
from . import storage

def evaluate(task: dict, agent: str) -> dict:
    run=execute(agent,task["request"],task["context"])
    return {**{k:v for k,v in task.items() if k not in {"context","gold"}},**run,
            "expected":task["gold"]["outcome"],"change":task["gold"]["change"],
            "fault":task["context"]["fault"],**score(task,run)}

def run_experiment(seed: int=SEED, model: bool=False, export: bool=True) -> int:
    labels=POLICIES.copy()
    if model:
        labels["L"]="Ollama · "+os.environ["AGENTSCOPE_MODEL"]
    cases=generate(seed)
    rng=random.Random(seed)
    pairs=[(c,a) for c in cases for a in labels]
    rng.shuffle(pairs)
    # Warm up deterministic routing without inspecting any held-out scores.
    for a in POLICIES:
        execute(a,"Check payment TX-1001",cases[0]["context"])
    rows=[evaluate(c,a) for c,a in pairs]
    df=pd.DataFrame(rows).sort_values(["id","agent"])
    test=df[df.split=="test"]
    summary=summarise(test)
    meta={"created":datetime.now(timezone.utc).isoformat(),"seed":seed,"labels":labels,
          "cases":len(cases),"scored":len(rows),"test_tasks":int(test.id.nunique()),
          "python":sys.version.split()[0],"platform":platform.system()+" "+platform.machine(),
          "versions":{p:version(p) for p in ["pandas","numpy","scipy"]},
          "sha256":hashlib.sha256(storage.pack(cases).encode()).hexdigest(),
          "comparisons":compare(test)}
    run=storage.save(cases,rows,labels,summary,meta)
    if export:
        save_dataset(cases)
        directory=ROOT/"results"
        directory.mkdir(exist_ok=True)
        (directory/"outcomes.csv").write_bytes(csv_bytes(df.drop(columns=["events"])))
        (directory/"summary.json").write_text(storage.pack({"run":run,"metadata":meta,"test":summary,
            "dev":summarise(df[df.split=="dev"])}),encoding="utf-8")
    logging.info("Stored experiment %d with %d outcomes",run,len(rows))
    return run

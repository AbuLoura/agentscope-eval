"""Immutable per-run records. Saving an incomplete experiment rolls back."""
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
import pandas as pd
from .dataset import ROOT

SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS experiments(
 run INTEGER PRIMARY KEY, created TEXT NOT NULL, metadata TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks(
 run INTEGER, id TEXT, payload TEXT NOT NULL, PRIMARY KEY(run,id),
 FOREIGN KEY(run) REFERENCES experiments(run));
CREATE TABLE IF NOT EXISTS agents(
 run INTEGER, agent TEXT, label TEXT NOT NULL, metrics TEXT NOT NULL, PRIMARY KEY(run,agent),
 FOREIGN KEY(run) REFERENCES experiments(run));
CREATE TABLE IF NOT EXISTS outcomes(
 run INTEGER, id TEXT, agent TEXT, success INTEGER NOT NULL, ms REAL NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(run,id,agent), FOREIGN KEY(run,id) REFERENCES tasks(run,id),
 FOREIGN KEY(run,agent) REFERENCES agents(run,agent));
CREATE TABLE IF NOT EXISTS events(
 run INTEGER, id TEXT, agent TEXT, step INTEGER, payload TEXT NOT NULL, PRIMARY KEY(run,id,agent,step),
 FOREIGN KEY(run,id,agent) REFERENCES outcomes(run,id,agent));
"""

def path() -> Path:
    return Path(os.getenv("AGENTSCOPE_DB",ROOT/"results/agentscope.sqlite"))

def pack(value) -> str:
    return json.dumps(value,ensure_ascii=False,allow_nan=False)

def save(tasks: list, rows: list, labels: dict, summary: dict, meta: dict) -> int:
    path().parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(path())) as db, db:
        db.executescript(SCHEMA)
        run=db.execute("INSERT INTO experiments(created,metadata) VALUES(?,?)",
                       (meta["created"],pack(meta))).lastrowid
        db.executemany("INSERT INTO tasks VALUES(?,?,?)",[(run,t["id"],pack(t)) for t in tasks])
        db.executemany("INSERT INTO agents VALUES(?,?,?,?)",
                       [(run,a,label,pack(summary[a])) for a,label in labels.items()])
        for row in rows:
            base=(run,row["id"],row["agent"])
            payload={k:v for k,v in row.items() if k!="events"}
            db.execute("INSERT INTO outcomes VALUES(?,?,?,?,?,?)",
                       (*base,row["success"],row["ms"],pack(payload)))
            db.executemany("INSERT INTO events VALUES(?,?,?,?,?)",
                           [(*base,e["step"],pack(e)) for e in row["events"]])
        return run

def select(query: str, args=()) -> list:
    if not path().is_file():
        return []
    with closing(sqlite3.connect(path().as_uri()+"?mode=ro",uri=True)) as db:
        return db.execute(query,args).fetchall()

def experiments() -> list:
    return [{"run":r,**json.loads(s)} for r,s in select("SELECT run,metadata FROM experiments ORDER BY run DESC")]

def frame(run: int) -> pd.DataFrame:
    return pd.DataFrame([json.loads(s) for s, in select(
        "SELECT payload FROM outcomes WHERE run=? ORDER BY id,agent",(run,))])

def replay(run: int, task: str) -> dict:
    result=select("SELECT payload FROM tasks WHERE run=? AND id=?",(run,task))
    if not result:
        return {}
    agents={}
    for a,payload in select("SELECT agent,payload FROM outcomes WHERE run=? AND id=? ORDER BY agent",(run,task)):
        events=select("SELECT payload FROM events WHERE run=? AND id=? AND agent=? ORDER BY step",(run,task,a))
        agents[a]={**json.loads(payload),"events":[json.loads(e) for e, in events]}
    return {"task":json.loads(result[0][0]),"agents":agents}

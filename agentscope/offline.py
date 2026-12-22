"""Build a portable browser reader with the original traces embedded, no server."""
import json
from . import storage
from .dataset import ROOT
from .probes import probes
from .experiment import evaluate
from .policies import POLICIES

def build():
    meta=storage.experiments()[0]
    run=meta["run"]
    rows=storage.frame(run)
    tasks=[]
    for task_id in sorted(rows.loc[rows.split=="test","id"].unique()):
        replay=storage.replay(run,task_id)
        tasks.append([replay["task"],{a:replay["agents"][a] for a in POLICIES}])
    for task in probes():
        tasks.append([task,{a:evaluate(task,a) for a in POLICIES}])
    encoded=json.dumps(tasks,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    template=(ROOT/"agentscope/reader.html").read_text(encoding="utf-8")
    (ROOT/"docs/index.html").write_text(template.replace("__DATA__",encoded),encoding="utf-8")

if __name__=="__main__":
    build()

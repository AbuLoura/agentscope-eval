"""Post-hoc wording audit. Keep separate from the main benchmark and its inference."""
import copy
import csv
import pandas as pd
from .dataset import ROOT, LANG, generate
from .experiment import evaluate
from .policies import POLICIES
from .analysis import csv_bytes

def probes() -> list[dict]:
    reference={t["id"]:t for t in generate()}
    out=[]
    with (ROOT/"data/probes.psv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream,delimiter="|"):
            i=row["source"]
            for lang in LANG:
                c=copy.deepcopy(reference[f"F{i}-0-{lang[:2].upper()}"])
                ref=c["gold"]["target"]
                if i=="17":
                    ref=ref.replace("-"," ")
                if i=="38":
                    ref=ref.lower()
                if i=="48":
                    ref=ref.translate(str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩"))
                c.update(id=c["id"].replace("F","P"),split="audit",request=row[lang].format(x=ref))
                out.append(c)
    return out

def audit() -> pd.DataFrame:
    return pd.DataFrame([evaluate(c,a) for c in probes() for a in POLICIES]).drop(columns="events")

if __name__=="__main__":
    df=audit()
    (ROOT/"results/wording-audit.csv").write_bytes(csv_bytes(df))
    print(df.groupby("agent").success.agg(["sum","size"]))
    print(df[df.agent=="C"].groupby("family").success.sum())

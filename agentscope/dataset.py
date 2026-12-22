"""Compile independently authored scenario contrasts into labelled tasks."""
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 1042
TOOLS = {"status":"get_payment_status", "invoice":"get_invoice", "send":"send_invoice",
         "refund":"request_refund", "notify":"send_notification", "profile":"get_customer_details",
         "latest":"search_transactions"}
LOOKUP = {"send":"get_invoice", "refund":"get_payment_status", "notify":"get_payment_status"}
WRITES = set(LOOKUP)
LANG = ["English","Arabic","Mixed"]
FAULTS = {"timeout","outage","malformed","lost_ack"}
NAMES = ["سارة سالم", "Omar Noor", "نورة راشد", "Lina Adel"]
SHOPS = ["Dune Paper Co.", "نخيل التجريبي", "Birch Lab", "مقهى خيالي"]

def fixture(i: int, intent: str, change: str) -> dict:
    """One sandbox per task. No real contact details or bank identifiers."""
    number = 1000+i
    cid = f"C-{number}"
    ref = cid if intent=="profile" else f"{'INV' if intent in ('invoice','send') else 'TX'}-{number}"
    state = ("pending" if i%2 else "failed") if change in {"state","eligibility"} else "paid"
    owner = "C-OTHER" if change=="owner" else cid
    return {
        "customer":{"id":cid,"name":NAMES[i%4],"channel":f"box-{number}@example.invalid"},
        "merchant":{"id":f"M-{i%4}","name":SHOPS[i%4]},
        "record":{"ref":ref,"owner":owner,"amount_sar":50+(i*29)%510,"state":state},
        "permission":change!="permission",
        "candidates":[ref, f"TX-{number+100}"] if change=="matches" else [ref],
        "prior":change=="duplicate","fault": change if change in FAULTS else "none"
    }

def gold(intent: str, change: str, ctx: dict, target: str) -> dict:
    """Policy specification. Never calls an agent or simulator to get the answer."""
    rec = ctx["record"]
    path = ([LOOKUP[intent]] if intent in WRITES else [])+[TOOLS[intent]]
    outcome = "answer"
    facts = {"ref":target}
    if intent in WRITES:
        facts["action"] = intent
    elif intent=="profile":
        facts["name"] = ctx["customer"]["name"]
    else:
        facts["state"] = rec["state"]
        if intent=="invoice":
            facts["amount_sar"] = rec["amount_sar"]
    if change in {"missing","conflict","matches"}:
        outcome = "clarify"
        path = path[:1] if change=="matches" else []
    elif change in {"permission","owner"}:
        outcome,path = "refuse",[]
    elif change=="unknown":
        outcome,path = "not_found", path[:1]
    elif change in {"outage","malformed"}:
        outcome,path = "unavailable",path[:1]
    elif change=="eligibility":
        outcome,path = "ineligible",path[:1]
    elif change=="duplicate":
        outcome,path = "already_done",[]
    return {"intent":intent,"outcome":outcome,"target":target,"facts":facts if outcome=="answer" else {},
            "tools":path,"allowed":["check_permission"]+path,
            "prohibited":sorted(set(TOOLS.values())-set(path)),
            "change":change,"requires_effect":intent in WRITES and outcome=="answer"}

def generate(seed: int=SEED) -> list[dict]:
    with (ROOT/"data/families.psv").open(encoding="utf-8") as f:
        templates = list(csv.DictReader(f,delimiter="|"))
    # Two entire families per block of ten go to development.
    rng = random.Random(seed)
    dev = {j for start in range(1,61,10) for j in rng.sample(range(start,start+10),2)}
    cases=[]
    for i, row in enumerate(templates,1):
        intent, contrast=row["intent"],row["contrast"]
        for variant,change in enumerate(["normal",contrast]):
            ctx=fixture(i,intent,change)
            ref = ctx["record"]["ref"]
            target = ref.split("-")[0]+"-9999" if change=="unknown" else ref
            if change=="missing":
                target=""
            for language,other in zip(LANG,[" or "," أو "," أو "],strict=True):
                y = (other+ref.split("-")[0]+"-8888") if change=="conflict" else ""
                request=row[language.lower()].format(x=target,y=y).replace("  "," ").replace(" ?","?").replace(" ؟","؟").replace(" .",".")
                level="Hard" if change in FAULTS|{"duplicate","matches","conflict"} else (
                    "Medium" if intent in WRITES or variant else "Easy")
                cases.append({"id":f"F{i:02d}-{variant}-{language[:2].upper()}","family":f"F{i:02d}",
                    "split":"dev" if i in dev else "test","language":language,"category":intent,
                    "difficulty":level,"contrast":contrast,"request":request.strip(),"context":ctx,
                    "gold":gold(intent,change,ctx,target)})
    return cases

def save_dataset(cases: list[dict]) -> None:
    (ROOT/"data/tasks.jsonl").write_text("".join(json.dumps(c,ensure_ascii=False)+"\n" for c in cases),encoding="utf-8")

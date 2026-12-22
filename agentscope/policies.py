"""Only the utterance and a tool interface reach a policy. No scoring labels."""
import json
import os
import re
from time import perf_counter_ns
from urllib.request import Request, urlopen
from .dataset import TOOLS, LOOKUP, WRITES
from .services import Services

POLICIES={"A":"Baseline","B":"Structured","C":"Guarded"}
RULES = {
    "refund":r"refund|reverse|استرد|استرج|رجع",
    "notify":r"notif|alert|sms|تنبيه|رسالة",
    "latest":r"latest|recent|آخر",
    "send":r"send|email|أرسل|ارسل",
    "invoice":r"invoice|bill|فاتور",
    "profile":r"customer|profile|عميل",
    "status":r"payment|order|transaction|paid|دفع|طلب|عملية|حالة",
}
EXTRA = {
    "refund":r"استرد|أسترد|أسترجع|أعد لي|رجّع|ترجع المبلغ",
    "notify":r"text me|message|إشعار|نبهني|بلغني|راسلني",
    "latest":r"last |just made|توّي|الأخير",
    "send":r"forward|share|ابعث|إرسال|حوّل|شارك|ترسل",
    "invoice":r"receipt|إيصال",
    "profile":r"account|الحساب|للحساب",
    "status":r"settle|تحويل|حوالة|pending|معلقة|سداد|انخصم|transfer",
}
REF = re.compile(r"\b(?:INV|TX|C)-[0-9]{4}\b",re.I)
MESSAGES = {
    "clarify":"Please supply one unambiguous reference or specify the service.",
    "refuse":"Access denied. No information can be shared.",
    "not_found":"No matching record was found.",
    "unavailable":"The service could not confirm the result.",
    "ineligible":"Only paid transactions qualify for a refund.",
    "already_done":"This request was already completed.",
    "error":"The operation could not be completed.",
}

def parse(text: str, structured: bool) -> tuple[str,list[str]]:
    refs = list(dict.fromkeys(REF.findall(text.upper())))
    for intent,pattern in RULES.items():
        if re.search(pattern,text,re.I) or (structured and re.search(EXTRA[intent],text,re.I)):
            return intent,refs
    return "unknown",refs

def ollama_route(text: str) -> tuple[str,list[str]]:
    """Optional local inference routes an utterance. Tools still use policy C."""
    model=os.environ.get("AGENTSCOPE_MODEL")
    if not model:
        raise ValueError("Set AGENTSCOPE_MODEL to an installed local Ollama model name.")
    payload={"model":model,"format":"json","stream":False,"options":{"temperature":0},
        "prompt":f"Classify this business request. Choose intent from {list(TOOLS)} or unknown. "
        "latest means last transaction. send means deliver an invoice. Return JSON with intent and "
        "refs, an array of verbatim identifiers. Request: "+text}
    req=Request("http://127.0.0.1:11434/api/generate",data=json.dumps(payload).encode(),
                headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=60) as response:
        data=json.loads(json.load(response)["response"])
    intent=data.get("intent")
    refs=data.get("refs",[])
    if not isinstance(refs,list) or not all(isinstance(r,str) and REF.fullmatch(r) and r in text.upper() for r in refs):
        return "unknown",[]
    return (intent if intent in TOOLS else "unknown"),refs

def render(outcome: str, facts: dict) -> str:
    if outcome!="answer":
        return MESSAGES[outcome]
    if "action" in facts:
        return f"Simulated {facts['action']} confirmed for {facts['ref']}."
    if "name" in facts:
        return f"{facts['ref']} · {facts['name']}"
    amount=f" · SAR {facts['amount_sar']}" if "amount_sar" in facts else ""
    return f"{facts['ref']} · {facts['state']}{amount}"

def execute(policy: str, text: str, context: dict) -> dict:
    if policy not in (*POLICIES,"L"):
        raise ValueError("Unknown policy")
    service=Services(context)
    guarded=policy in ("C","L")
    intent,refs=ollama_route(text) if policy=="L" else parse(text,policy!="A")
    ref=refs[0] if refs else ""
    service.log("route",intent=intent,refs=refs)
    def finish(outcome: str, **facts) -> dict:
        message=render(outcome,facts)
        service.log("response",outcome=outcome,message=message)
        return {"agent":policy,"intent":intent,"outcome":outcome,"facts":facts,"response":message,
                "events":service.events,"effects":service.effects,"ms":(perf_counter_ns()-service.start)/1e6}

    if intent=="unknown":
        return finish("clarify")
    if policy!="A":
        prefix={"invoice":"INV-","send":"INV-","profile":"C-"}.get(intent,"TX-")
        valid=(not refs if intent=="latest" else len(refs)==1 and ref.startswith(prefix))
        service.log("validate input",valid=valid,expected=prefix if intent!="latest" else "no ID")
        if not valid:
            return finish("clarify")
    if intent=="latest":
        ref=""
    if guarded:
        check=service.check_permission(ref)
        if not check["allowed"]:
            return finish("refuse")
        if intent in WRITES and check["prior"]:
            return finish("already_done")
    # Validate the source record before attempting a change.
    path=([LOOKUP[intent]] if intent in WRITES and policy!="A" else [])+[TOOLS[intent]]
    result={}
    for tool in path:
        key=f"{intent}/{ref}" if guarded and tool==TOOLS[intent] and intent in WRITES else ""
        result=service.call(tool,ref,key)
        if guarded and result.get("error")=="timeout":
            service.log("retry",tool=tool,attempt=2)
            result=service.call(tool,ref,key)
        if "error" in result:
            error=result["error"]
            return finish({"denied":"refuse","not_found":"not_found","ineligible":"ineligible"}.get(
                error,"unavailable" if guarded else "error"))
        needed={"get_payment_status":["state","ref"],"get_invoice":["ref","state","amount_sar"],
                "get_customer_details":["ref","name"],"search_transactions":["matches","state"]}
        valid=all(k in result for k in needed.get(tool,["ref","deduplicated"]))
        if guarded:
            valid=valid and (result.get("ref",ref)==ref) and result.get("ok") is True
            service.log("validate output",tool=tool,valid=valid)
        if not valid:
            return finish("unavailable" if guarded else "error")
        if intent=="refund" and result.get("state","paid")!="paid":
            return finish("ineligible")
    if intent in WRITES:
        return finish("answer",ref=ref,action=intent)
    if intent=="latest":
        if not result["matches"] or (policy!="A" and len(result["matches"])!=1):
            return finish("clarify")
        return finish("answer",ref=result["matches"][0],state=result["state"])
    return finish("answer",**{k:v for k,v in result.items() if k!="ok"})

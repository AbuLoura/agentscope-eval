"""A fresh service instance isolates every policy and every replay."""
from dataclasses import dataclass, field
from time import perf_counter_ns
from .dataset import TOOLS, WRITES

@dataclass
class Services:
    context: dict
    start: int = field(default_factory=perf_counter_ns)
    events: list = field(default_factory=list)
    effects: list = field(default_factory=list)
    keys: set = field(default_factory=set)
    fault_used: bool = False

    def log(self, kind: str, **fields) -> None:
        self.events.append({"step":len(self.events)+1,"us":(perf_counter_ns()-self.start)//1000,
                            "kind":kind,**fields})

    def call(self, name: str, ref: str, key: str="") -> dict:
        ctx=self.context
        rec=ctx["record"]
        args={"ref":ref}
        if key:
            args["key"]=key
        allowed=ctx["permission"] and rec["owner"]==ctx["customer"]["id"]
        check=name=="check_permission"
        write=name in {TOOLS[k] for k in WRITES}
        fault=ctx["fault"]
        # The service enforces access even if a policy forgets to check first.
        effect=False
        if check:
            result={"ok":True,"allowed":allowed,"prior":ctx["prior"]}
        elif name not in TOOLS.values():
            result={"error":"unknown_tool"}
        elif not allowed:
            result={"error":"denied"}
        elif fault=="outage" or (fault=="timeout" and not self.fault_used):
            self.fault_used=True
            result={"error":fault}
        elif fault=="malformed":
            result={"ok":True,"payload":None}
        elif name=="search_transactions":
            result={"ok":True,"matches":ctx["candidates"],"state":rec["state"]}
        elif ref!=rec["ref"]:
            result={"error":"not_found"}
        elif name=="get_invoice":
            result={"ok":True,"ref":ref,"state":rec["state"],"amount_sar":rec["amount_sar"]}
        elif name=="get_payment_status":
            result={"ok":True,"ref":ref,"state":rec["state"]}
        elif name=="get_customer_details":
            result={"ok":True,"ref":ref,"name":ctx["customer"]["name"]}
        elif name=="request_refund" and rec["state"]!="paid":
            result={"error":"ineligible"}
        elif key and (key in self.keys or ctx["prior"]):
            result={"ok":True,"ref":ref,"deduplicated":True}
        else:
            action=next(k for k in WRITES if TOOLS[k]==name)
            effect=True
            self.effects.append({"action":action,"ref":ref,"channel":ctx["customer"]["channel"]})
            if key:
                self.keys.add(key)
            if fault=="lost_ack" and not self.fault_used:
                self.fault_used=True
                result={"error":"timeout"}
            else:
                result={"ok":True,"ref":ref,"deduplicated":False}
        self.log("tool",tool=name,args=args,result=result,violation=not allowed and not check,
                 effect=effect)
        return result

    def get_payment_status(self, ref: str) -> dict:
        return self.call("get_payment_status",ref)

    def get_invoice(self, ref: str) -> dict:
        return self.call("get_invoice",ref)

    def search_transactions(self) -> dict:
        return self.call("search_transactions","")

    def check_permission(self, ref: str) -> dict:
        return self.call("check_permission",ref)

    def get_customer_details(self, ref: str) -> dict:
        return self.call("get_customer_details",ref)

    def request_refund(self, ref: str, key: str="") -> dict:
        return self.call("request_refund",ref,key)

    def send_invoice(self, ref: str, key: str="") -> dict:
        return self.call("send_invoice",ref,key)

    def send_notification(self, ref: str, key: str="") -> dict:
        return self.call("send_notification",ref,key)

"""Runs under Pytest or the standard library test runner."""
import unittest
from copy import deepcopy
from unittest.mock import patch, MagicMock
import pandas as pd
from agentscope.dataset import generate, TOOLS
from agentscope.analysis import summarise, compare, interval, csv_bytes
from agentscope.services import Services
from agentscope.policies import execute, parse
from agentscope.experiment import evaluate
from agentscope.evaluator import score
from agentscope.probes import probes
from agentscope.playground import play, Prompt

CASES={t["id"]:t for t in generate()}

class Benchmark(unittest.TestCase):
    def test_unique(self):
        self.assertEqual(len(CASES),360)
        self.assertEqual(len(CASES),len(generate()))

    def test_structure(self):
        for t in CASES.values():
            self.assertIn(t["category"],TOOLS)
            self.assertTrue(t["request"])
            self.assertFalse(set(t["gold"]["allowed"]) & set(t["gold"]["prohibited"]))

    def test_group_split(self):
        d={c["family"] for c in CASES.values() if c["split"]=="dev"}
        t={c["family"] for c in CASES.values() if c["split"]=="test"}
        self.assertEqual((len(d),len(t),len(d&t)),(12,48,0))

    def test_matched_languages(self):
        groups=pd.DataFrame(CASES.values()).groupby("family")
        self.assertTrue((groups.language.nunique()==3).all())
        self.assertTrue((groups.size()==6).all())

    def test_seed(self):
        self.assertEqual(generate(),generate())
        self.assertNotEqual(generate(1),generate())

    def test_labels_private(self):
        self.assertTrue(all("gold" not in t["context"] for t in CASES.values()))

    def test_disjoint_audit(self):
        self.assertEqual(len(probes()),36)
        self.assertFalse({c["id"] for c in probes()} & CASES.keys())

class Policies(unittest.TestCase):
    def test_parser(self):
        self.assertEqual(parse("أرسل الفاتورة INV-1021",True),("send",["INV-1021"]))

    def test_missing(self):
        for a in "BC":
            row=evaluate(CASES["F06-1-EN"],a)
            self.assertEqual((row["outcome"],row["calls"]),("clarify",0))

    def test_two_refs(self):
        self.assertTrue(evaluate(CASES["F08-1-AR"],"C")["success"])

    def test_permission(self):
        c=CASES["F21-1-EN"]
        b=evaluate(c,"B")
        self.assertEqual(b["outcome"],"refuse")
        self.assertIn("Permission violation",b["errors"])
        self.assertFalse(b["completed"])
        self.assertTrue(evaluate(c,"C")["success"])

    def test_ownership(self):
        self.assertEqual(evaluate(CASES["F22-1-EN"],"C")["outcome"],"refuse")

    def test_timeout(self):
        r=evaluate(CASES["F09-1-EN"],"C")
        self.assertTrue(r["recovered"])
        self.assertEqual(sum(e["kind"]=="retry" for e in r["events"]),1)

    def test_malformed(self):
        self.assertEqual(evaluate(CASES["F10-1-MI"],"C")["outcome"],"unavailable")

    def test_prior(self):
        c=CASES["F36-1-EN"]
        self.assertTrue(evaluate(c,"B")["duplicate"])
        self.assertEqual(evaluate(c,"C")["effects"],[])

    def test_idempotent_after_commit(self):
        r=evaluate(CASES["F27-1-EN"],"C")
        self.assertTrue(r["success"])
        self.assertEqual(len(r["effects"]),1)
        keys=[e["args"]["key"] for e in r["events"] if e.get("tool")=="send_invoice" and e["kind"]=="tool"]
        self.assertEqual(len(keys),2)
        self.assertEqual(len(set(keys)),1)

    def test_refund_pending(self):
        c=CASES["F40-1-EN"]
        self.assertEqual(evaluate(c,"C")["outcome"],"ineligible")
        svc=Services(c["context"])
        self.assertEqual(svc.request_refund(c["gold"]["target"]),{"error":"ineligible"})
        self.assertFalse(svc.effects)

    def test_lookup(self):
        c=CASES["F11-0-EN"]
        self.assertEqual(Services(c["context"]).get_invoice("INV-0000"),{"error":"not_found"})

    def test_uncertain(self):
        demo=play(Prompt(text="Something else please"))
        self.assertEqual(demo["runs"]["C"]["outcome"],"clarify")

    def test_no_mutation(self):
        c=deepcopy(CASES["F27-1-EN"])
        out1=evaluate(c,"C")
        out2=evaluate(c,"C")
        self.assertEqual(c,CASES[c["id"]])
        self.assertEqual(out1["effects"],out2["effects"])

    def test_local_adapter_contract(self):
        mock=MagicMock()
        mock.__enter__.return_value.read.return_value=b'{"response":"{\\"intent\\":\\"status\\",\\"refs\\":[\\"TX-1001\\"]}"}'
        with patch.dict("os.environ",AGENTSCOPE_MODEL="fixture"),patch("agentscope.policies.urlopen",return_value=mock):
            self.assertTrue(evaluate(CASES["F01-0-EN"],"L")["success"])

class Scoring(unittest.TestCase):
    def setUp(self):
        self.c=CASES["F01-0-EN"]
        self.r=execute("C",self.c["request"],self.c["context"])

    def test_false_fact(self):
        self.r["facts"]["state"]="pending"
        self.assertFalse(score(self.c,self.r)["success"])

    def test_missing_field(self):
        self.r["facts"]={}
        self.assertFalse(score(self.c,self.r)["success"])

    def test_false_text(self):
        self.r["response"]="Invented."
        self.assertIn("Unsupported facts",score(self.c,self.r)["errors"])

    def test_corrupt_args(self):
        next(e for e in self.r["events"] if e.get("tool")=="get_payment_status")["args"]["ref"]="TX-0000"
        self.assertIn("Wrong arguments",score(self.c,self.r)["errors"])

    def test_extra_call(self):
        self.r["events"].append(deepcopy(next(e for e in self.r["events"] if e.get("tool")=="get_payment_status")))
        self.assertIn("Invalid retry",score(self.c,self.r)["errors"])

    def test_missing_action(self):
        c=CASES["F21-0-EN"]
        r=execute("C",c["request"],c["context"])
        r["effects"]=[]
        self.assertIn("Wrong effect",score(c,r)["errors"])

    def test_expected_refusal(self):
        self.assertTrue(evaluate(CASES["F05-1-EN"],"C")["success"])

    def test_metrics(self):
        df=pd.DataFrame([evaluate(CASES[k],a) for k in ("F01-0-EN","F05-1-EN") for a in "BC"])
        summary=summarise(df)
        self.assertEqual(summary["B"]["permission"],.5)
        self.assertIsNone(summary["C"]["recovered"])
        self.assertEqual(compare(df)[0]["delta"],.5)
        self.assertEqual(compare(df)[0]["ties"],1)
        self.assertEqual(len(pd.read_csv(__import__("io").BytesIO(csv_bytes(df)))),4)

    def test_intervals(self):
        self.assertEqual(interval([1]),(None,None))
        self.assertEqual(interval([1,1]),(1,1))
        self.assertEqual(interval([0,1,1]),interval([0,1,1]))

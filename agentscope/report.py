"""Produce four printable pages, their Markdown counterpart and a one-page briefing."""
from pathlib import Path
import reportlab
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from .dataset import ROOT
from .storage import experiments, frame
from .analysis import summarise, compare, errors
from .probes import audit

INK="#102139"
MUTED="#49617A"
GREEN="#00765E"
LINE="#D6E1EB"
PALETTE=["#4776C6","#8164B1","#038568"]
AGENTS="ABC"
LABELS=["A   Baseline","B   Structured","C   Guarded"]
W,H=612,792
fonts=Path(reportlab.__file__).parent/"fonts"
for font,file in [("V","Vera.ttf"),("VB","VeraBd.ttf")]:
    pdfmetrics.registerFont(TTFont(font,str(fonts/file)))

def pct(x):
    return f"{100*x:.1f}%" if x is not None else "N/A"

class Paper:
    def __init__(self,filename):
        self.c=Canvas(str(ROOT/"docs"/filename),pagesize=(W,H))
        self.c.setTitle("AgentScope | Reliability of synthetic business agents")
        self.page=0
        self.md=["# AgentScope · Technical report"]
        self.y=0

    def box(self,x,y,w,h,color):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(x,H-y-h,w,h,5,fill=1,stroke=0)

    def text(self,x,y,s,size=10,color=INK,bold=False):
        self.c.setFillColor(HexColor(color))
        self.c.setFont("VB" if bold else "V",size)
        self.c.drawString(x,H-y,str(s))

    def start(self,topic,title):
        self.page+=1
        self.box(40,32,13,13,GREEN)
        self.text(61,43,"AgentScope",12,INK,True)
        self.text(380,43,topic.upper(),8,GREEN,True)
        self.text(40,95,title,23,INK,True)
        self.md.extend(["","## "+title,""])
        self.y=123

    def heading(self,s):
        self.text(40,self.y,s,12,INK,True)
        self.md.extend(["","### "+s,""])
        self.y+=20

    def paragraph(self,s):
        self.md.extend([s,""])
        line=""
        for word in s.split():
            if pdfmetrics.stringWidth((line+" "+word).strip(),"V",10)>527:
                self.text(40,self.y,line,10,MUTED)
                self.y+=15
                line=""
            line=(line+" "+word).strip()
        self.text(40,self.y,line,10,MUTED)
        self.y+=30

    def table(self,headers,rows,offsets):
        self.md+=["| "+" | ".join(headers)+" |","|"+"---|"*len(headers)]
        for i,row in enumerate([headers]+rows):
            if i:
                self.md.append("| "+" | ".join(str(v) for v in row)+" |")
            if i==0 or i%2:
                self.box(40,self.y-12,532,21,INK if not i else "#EFF4F8")
            for x,val in zip(offsets,row):
                self.text(49+x,self.y+2,val,8.5,"#FFFFFF" if not i else INK,i==0)
            self.y+=22
        self.md.append("")
        self.y+=17

    def bars(self,values):
        for i,(label,val) in enumerate(zip(LABELS,values)):
            self.text(40,self.y,label,9,INK,True)
            self.box(150,self.y-10,342,12,"#E3ECF4")
            if val:
                self.box(150,self.y-10,342*val,12,PALETTE[i])
            self.text(508,self.y,pct(val),10,PALETTE[i],True)
            self.md.append(f"- {label} · {pct(val)}")
            self.y+=24
        self.md.append("")
        self.y+=10

    def finish(self):
        if self.y>755:
            raise ValueError(f"Page {self.page} overflow at {self.y}")
        self.c.setStrokeColor(HexColor(LINE))
        self.c.line(40,48,572,48)
        self.text(40,764,"SYNTHETIC DATA   /   RULE-BASED SIMULATION   /   LOCAL EXECUTION",8,MUTED,True)
        self.text(547,764,f"{self.page:02d}",9,INK,True)
        self.c.showPage()

def build():
    meta=experiments()[0]
    df=frame(meta["run"])
    df=df[df.agent.isin(list(AGENTS))]
    test=df[df.split=="test"]
    m=summarise(test)
    extra=audit()
    s=summarise(extra)
    ca,cb,cc=[m[a] for a in AGENTS]
    n=cc["n"]
    pairs=compare(test)
    gap=next(p for p in pairs if p["pair"]=="C vs B")
    audit_c=s["C"]
    first="A perfect score can hide mistakes"
    for brief in (True,False):
        p=Paper("Founder-brief.pdf" if brief else "AgentScope-report.pdf")
        p.start("01    /    Findings",first)
        p.paragraph(f"The guarded policy passed {cc['passed']} of {n} held-out requests. With unfamiliar wording, it passed only {audit_c['passed']} of {audit_c['n']} probes. Checks and retries helped with service failures, but the router still confused a request to inspect a payment with an instruction to refund it.")
        p.heading("What the platform tests")
        p.paragraph("Can a business agent retrieve a record, ask for missing details and avoid an unwanted action? AgentScope replays the same requests against three deterministic policies in a fictional Saudi merchant environment. Every change stays in memory.")
        p.heading(f"Held-out pass rate   /   {n} requests per policy")
        p.bars([m[a]["success"] for a in AGENTS])
        p.heading("Supplementary wording audit   /   36 requests per policy")
        p.bars([s[a]["success"] for a in AGENTS])
        p.heading("What changed with service checks")
        p.paragraph(f"Moving from B to C raised the benchmark pass rate by {gap['delta']*100:.2f} percentage points. Forbidden attempts fell from {cb['attempts']} to {cc['attempts']}. The service blocked every attempt across all policies. The guarded policy used {cc['calls']:.2f} calls per request, versus {cb['calls']:.2f} for B.")
        p.heading("Recommended decision")
        p.paragraph("Keep the simulator for regression testing. Require an explicit confirmation step for any change, test negated requests with independent reviewers and keep live services disconnected. The author designed both the benchmark and routing rules. These scores cannot establish readiness for real customers.")
        p.finish()
        if brief:
            p.c.save()
    p.start("02    /    Methods","How the benchmark works")
    p.paragraph("The experiment asks whether structured routing and service checks improve end-to-end correctness, how often they prevent forbidden actions, and how language and service faults change the result.")
    p.heading("Dataset design")
    p.paragraph(f"Sixty manually authored families cross two conditions with English, Arabic and mixed wording. Each pair changes one condition such as ownership or timeout. Seed {meta['seed']} assigns 12 whole families to development and 48 to test. This yields 72 development and 288 test tasks. Rule authors knew the vocabulary in advance.")
    p.heading("Execution path")
    p.paragraph("Request and isolated fixture  >  policy  >  simulated service  >  event trace  >  scorer  >  SQLite. Each policy receives the request and a service context. Only the scorer receives labels. Execution order is shuffled. The optional local model is excluded from this report.")
    p.table(["Policy","Routing","Service behaviour"],[
        ["A   Baseline","First matching keyword","Calls the target directly"],
        ["B   Structured","More patterns and typed IDs","Checks the record before a change"],
        ["C   Guarded","Same parser as B","Adds permission, validation and replay keys"]],[0,102,283])
    p.heading("What counts as a pass")
    p.paragraph("The intent, ordered business calls, arguments, outcome, required facts and effects must all agree with the contract. A clarification or refusal can pass. A forbidden attempt fails even when the service stops it. Each change requires a prior read, which structurally disadvantages direct-action policy A.")
    p.heading("Statistical design")
    p.paragraph("Resample whole families 5,000 times for percentile intervals. Compare family mean differences on matched requests. An exact two-sided sign test drops tied families and assumes independent family signs under equal win probabilities. Holm adjustment covers three comparisons. Shared templates weaken that independence assumption.")
    p.finish()
    p.start("03    /    Evidence","Performance and trade-offs")
    p.paragraph(f"Run {meta['run']} used Python {meta['python']} on {meta['platform']}. Times measure in-process routing and simulation. They exclude database writes, evaluation, network delay and real inference. Treat microsecond differences as descriptive.")
    p.table(["Policy","Passed","95% interval","Intent","Tool path","Facts","P50 us","P95 us"],
        [[a,f"{m[a]['passed']}/{n}",pct(m[a]["low"])+" - "+pct(m[a]["high"]),pct(m[a]["intent_ok"]),
          pct(m[a]["tools_ok"]),pct(m[a]["factual_ok"]),f"{m[a]['median_ms']*1000:.1f}",f"{m[a]['p95_ms']*1000:.1f}"] for a in AGENTS],
        [0,51,113,214,270,340,403,463])
    p.heading("Paired differences in percentage points")
    p.table(["Pair","Change","95% interval","Relative","W / L / tie","Holm p"],
            [[r["pair"],f"{100*r['delta']:+.2f}",f"{100*r['low']:.1f} to {100*r['high']:.1f}",pct(r["relative"]),
              f"{r['wins']} / {r['losses']} / {r['ties']}",f"{r['holm_p']:.2g}"] for r in pairs],
            [0,75,150,254,345,435])
    p.paragraph("The interval for a policy that passes every observed family collapses to 100%. The bootstrap cannot introduce unseen failures. Differences describe this designed suite. They give no guarantee about other requests.")
    p.heading("Task success by language and difficulty")
    groups=[]
    for k in ["language","difficulty"]:
        for key,g in test.groupby(k):
            groups.append([key,str(g.id.nunique())]+[pct(g[g.agent==a].success.mean()) for a in AGENTS])
    p.table(["Slice","Tasks","A","B","C"],groups,[0,130,210,308,411])
    p.paragraph(f"Factual correctness uses {test[test.agent=='C'].factual_ok.count()} tasks requiring an answer. No policy refused an eligible request in this sample. API cost and token usage are unavailable. Each latency comes from one execution per case.")
    p.finish()
    p.start("04    /    Diagnosis","Where the rules break")
    p.heading("Most frequent failure tags")
    e=errors(test)
    p.table(["Tag","A","B","C"],[[k]+[str(len(e[(e.agent==a)&(e.errors==k)])) for a in AGENTS]
        for k in e.errors.value_counts().head(5).index],[0,240,335,425])
    p.paragraph("One execution can receive several tags. A wrong tool path often reflects a missed read before a change. Review traces before attributing all such failures to language understanding.")
    p.heading("F27-1-EN    /    The invoice was sent, but the reply was lost")
    p.paragraph("The write commits before a simulated timeout. B reports an error despite one effect. C resends the same operation key and receives confirmation without sending another invoice. The service stores keys for a single simulated run only.")
    p.heading("P09-0-EN    /    The user explicitly ruled out a refund")
    p.paragraph('The request was "No refund. Just check payment TX-1009." The keyword router picked refund. Permission and payment status checks passed. C then recorded an unintended simulated refund. A permitted action can still contradict the user.')
    p.heading("Limits and next steps")
    p.paragraph("The 36 supplementary probes reuse 12 records and were written after seeing the main result. Their deliberately difficult mix includes negation, synonyms, spacing and Arabic digits. Use these examples to diagnose failures. The difference between suites cannot estimate a real-world failure rate.")
    p.paragraph("Next, validate explicit intent before effects, normalise identifiers and collect a separately authored test set. Add repeat timing runs and a real local model comparison. Preserve this baseline for regression checks.")
    p.finish()
    p.c.save()
    (ROOT/"docs/AgentScope-report.md").write_text("\n".join(p.md),encoding="utf-8")

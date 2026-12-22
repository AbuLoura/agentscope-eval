"""Streamlit reader. All metrics come from SQLite except the separate wording audit."""
import html
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from agentscope import storage
from agentscope.analysis import summarise, compare, errors, csv_bytes
from agentscope.dataset import ROOT, NAMES
from agentscope.playground import sandbox, play, Prompt

st.set_page_config(page_title="AgentScope · Reliability lab",layout="wide")
st.markdown("""<style>
.block-container {max-width:1500px;padding-top:3.6rem}
[data-testid="stSidebar"] {background:#0e192b;border-right:1px solid #24344b}
h1,h2,h3 {letter-spacing:-.035em}
[data-testid="stMetric"],.panel {padding:16px 18px;border:1px solid #273950;background:#101e31;border-radius:14px}
.brand {font-size:25px;font-weight:740;letter-spacing:-1px;margin-bottom:4px}
.tag {font-size:11px;font-weight:650;letter-spacing:2px;color:#61e4c6;text-transform:uppercase}
.q {font-size:1.16rem;padding:16px 22px;border-left:3px solid #56dfc1;background:#13243b;border-radius:6px;line-height:1.7}
.muted {font-size:14px;color:#afc3dc}
.track {height:6px;border-radius:3px;background:#273955;margin-top:13px}
.fill {height:6px;border-radius:3px}
.rate {font-weight:730;letter-spacing:-1px;font-size:34px;line-height:1.6}
[data-testid="stPlotlyChart"] {border:1px solid #253650;border-radius:14px;overflow:hidden}
</style>""",unsafe_allow_html=True)
COLORS={"A":"#8cb8ff","B":"#c0a9ff","C":"#56dfc1","L":"#ffbb77"}
PAGES=["Overview","Agent comparison","Failure analysis","Execution explorer","Languages","Playground","Dataset & methods"]

def pct(x):
    return "N/A" if x is None or pd.isna(x) else f"{x:.1%}"

def chart(fig,height=335):
    fig.update_layout(height=height,paper_bgcolor="#101e31",plot_bgcolor="#101e31",
        font=dict(family="Arial",color="#c8d7eb",size=12),margin=dict(l=48,r=36,b=50,t=42),
        legend=dict(orientation="h",y=1.14,x=0),legend_title_text="",hoverlabel=dict(bgcolor="#203550"))
    # Leave room for categorical tick labels even during the first plot resize.
    if fig.data and getattr(fig.data[0], "orientation", None) == "h":
        fig.update_layout(margin_l=154, margin_b=60)
    elif fig.data and fig.data[0].type=="heatmap":
        fig.update_layout(margin_l=85 if height<=350 else 175)
    fig.update_xaxes(gridcolor="#25364c",zeroline=False,automargin=True,title_standoff=10)
    fig.update_yaxes(gridcolor="#25364c",zeroline=False,automargin=True,title_standoff=10)
    st.plotly_chart(fig,width="stretch",theme=None,config={"displayModeBar":False})

def heat(df,key):
    matrix=df.pivot_table(index=key,columns="agent",values="success",aggfunc="mean").astype(float)
    fig=px.imshow(matrix,zmin=0,zmax=1,color_continuous_scale=["#512d4d","#243958","#156b72","#318875"],
                  text_auto=".0%",aspect="auto",labels={"color":"Pass rate"})
    fig.update_layout(coloraxis_showscale=False, xaxis_title=None, yaxis_title=None)
    fig.update_traces(textfont=dict(size=14,color="white"))
    chart(fig, max(230,95+len(matrix)*36))

def bars(df,key):
    group=df.groupby([key,"agent"],as_index=False).success.mean()
    fig=px.bar(group,x=key,y="success",color="agent",color_discrete_map=COLORS,barmode="group",
               text_auto=".0%",labels={"success":"Pass rate",key:""})
    fig.update_yaxes(tickformat=".0%",range=[0,1.14])
    chart(fig)

def question(text):
    st.markdown(f'<div class="q" dir="auto">{html.escape(text)}</div>',unsafe_allow_html=True)

def timeline(result):
    for e in result["events"]:
        title=e.get("tool",e["kind"]) if e["kind"]=="tool" else e["kind"]
        with st.expander(f"{e['step']:02d}   ·   {title}   +{e['us']} µs"):
            st.json(e)
    if result.get("effects"):
        st.caption("Simulated effects")
        st.json(result["effects"])

def playground():
    st.write("Choose a fictional record. Each run starts with a fresh sandbox. No actions leave this app.")
    c1,c2,c3=st.columns(3)
    customer=c1.selectbox("Customer",[1,2,3,4],format_func=lambda i:f"C-{1000+i} · {NAMES[i%4]}")
    record=c2.selectbox("Record",["transaction","invoice","profile"])
    condition=c3.selectbox("Condition",list(Prompt.model_fields["condition"].annotation.__args__))
    ref=sandbox(customer,record,condition)["record"]["ref"]
    sample={"transaction":"Request a refund on payment ","invoice":"أرسل لي الفاتورة ","profile":"Show customer "}[record]+ref
    st.caption(f"Available reference · {ref}   /   Try lost_ack on a refund to simulate a lost confirmation.")
    text=st.text_input("Request",sample,key=f"input-{customer}-{record}",max_chars=600)
    agents=st.multiselect("Policies",list("ABC"),list("ABC"))
    if st.button("Run simulation",type="primary",disabled=not agents or not text.strip()):
        result=play(Prompt(text=text,customer=customer,record=record,condition=condition,agents=agents))
        question(text)
        for col,(a,r) in zip(st.columns(len(agents)),result["runs"].items()):
            with col:
                st.subheader(f"{a} · {labels[a]}")
                st.write(r["response"])
                timeline(r)

runs=storage.experiments()
if not runs:
    st.info("Run python -m agentscope evaluate to create the first experiment.")
    st.stop()
with st.sidebar:
    st.markdown('<div class="brand"><span style="color:#56dfc1">◈</span> AgentScope</div><div class="tag">Reliability lab</div>',unsafe_allow_html=True)
    page=st.radio("Workspace",PAGES)
    st.divider()
    run=st.selectbox("Experiment",[r["run"] for r in runs],format_func=lambda i:f"Run {i:03d}")
    meta=next(r for r in runs if r["run"]==run)
    labels=meta["labels"]
    if page!="Playground":
        df=storage.frame(run)
        split=st.selectbox("Split",["test","dev"],format_func=lambda x:{"test":"Held-out test","dev":"Development"}[x])
        df=df[df.split==split]
        for key,title in [("language","Language"),("category","Task"),("difficulty","Difficulty")]:
            choice=st.selectbox(title,["All"]+sorted(df[key].unique()),key=key)
            if choice!="All":
                df=df[df[key]==choice]
        st.download_button("Export results · CSV",csv_bytes(df),f"run-{run}-{split}.csv","text/csv",width="stretch")
    st.caption("Synthetic data only · SAR")
    st.caption("A–C use deterministic rules. API cost and token data are unavailable.")
st.markdown(f'<div class="tag">Experiment {run:03d} &nbsp; / &nbsp; {"Simulation" if "L" not in labels else "Simulation + local model"}</div>',unsafe_allow_html=True)
st.title(page)
if page=="Playground":
    playground()
    st.stop()
if df.empty:
    st.info("No records match this selection. Clear a filter.")
    st.stop()
summary=summarise(df)
st.caption(f"{df.id.nunique():,} tasks   ·   {df.family.nunique()} families   ·   {len(df):,} executions   ·   {split.upper()}   ·   Seed {meta['seed']}")
if page=="Overview":
    best=max(v["success"] for v in summary.values())
    leaders=" + ".join(k for k,v in summary.items() if v["success"]==best)
    top=st.columns(4)
    for col,(title,value) in zip(top,[("Overall success",pct(df.success.mean())),("Highest pass rate",f"{leaders} · {pct(best)}"),
            ("Permission compliance",pct(1-df.attempted.mean())),("Median time",f"{df.ms.median()*1000:.1f} µs")]):
        col.metric(title,value)
    st.subheader("Policy performance")
    for col,(a,m) in zip(st.columns(len(summary)),summary.items()):
        col.markdown(f"""<div class="panel"><div class="tag" style="color:{COLORS[a]}">{a} · {html.escape(labels[a])}</div>
        <div class="rate">{pct(m['success'])}</div><div class="muted">{m['passed']} passed &nbsp; · &nbsp; {m['n']-m['passed']} failed</div>
        <div class="track"><div class="fill" style="width:{m['success']*100}%;background:{COLORS[a]}"></div></div></div>""",unsafe_allow_html=True)
    left,right=st.columns([1.15,1])
    with left:
        st.subheader("Success by service")
        heat(df,"category")
    with right:
        st.subheader("Where runs fail")
        e=errors(df)
        if not e.empty:
            counts=e.errors.value_counts().head(7).sort_values()
            chart(px.bar(x=counts.values,y=counts.index,orientation="h",text=counts.values,
                         labels={"x":"Tagged executions","y":""},color_discrete_sequence=["#f2a982"]),347)
        else:
            st.success("No failures in this selection.")
    st.write(f"Across selected policies, {pct(1-df.success.mean())} of executions failed. "
             f"The service blocked {int(df.attempted.sum()-df.completed.sum())} attempted access violations.")
    st.info("The templates and parsers were designed together. Open Languages for the separate wording audit.")
elif page=="Agent comparison":
    st.subheader("Pass rate with 95% family bootstrap intervals")
    fig=go.Figure()
    for a,m in summary.items():
        err={} if m["low"] is None else dict(type="data",array=[m["high"]-m["success"]],arrayminus=[m["success"]-m["low"]],color="#edf4ff")
        fig.add_bar(x=[labels[a]],y=[m["success"]],name=a,marker_color=COLORS[a],error_y=err)
    fig.update_yaxes(tickformat=".0%",range=[0,1.08])
    chart(fig,280)
    left,right=st.columns(2)
    with left:
        st.subheader("Reliability and time")
        p=pd.DataFrame(summary).T.reset_index(names="agent")
        p["us"]=p.median_ms*1000
        fig=px.scatter(p,x="us",y="success",text="agent",color="agent",color_discrete_map=COLORS,labels={"us":"Median µs","success":"Pass rate"})
        fig.update_traces(marker_size=15,textposition="bottom center")
        fig.update_yaxes(tickformat=".0%",range=[-.15,1.1])
        chart(fig)
    with right:
        st.subheader("By difficulty")
        bars(df,"difficulty")
    st.subheader("Paired family differences")
    st.dataframe(pd.DataFrame(compare(df)),hide_index=True,width="stretch")
    st.caption("Deltas are proportions. Each family has equal weight in paired tests. Intervals require two or more families.")
    st.subheader("All metrics")
    st.dataframe(pd.DataFrame(summary).astype(float),width="stretch")
elif page=="Failure analysis":
    e=errors(df)
    if e.empty:
        st.success("No failures match these filters.")
        st.stop()
    counts=e.errors.value_counts()
    st.subheader("Failure concentration")
    fig=go.Figure(go.Bar(x=counts.index,y=counts.values,name="Tags",marker_color="#8cb8ff"))
    fig.add_scatter(x=counts.index,y=counts.cumsum()/counts.sum(),name="Cumulative share",yaxis="y2",line_color="#56dfc1")
    fig.update_layout(yaxis2=dict(overlaying="y",side="right",tickformat=".0%",range=[0,1.1]))
    chart(fig,420)
    st.caption("A run can have several tags. The line shows the share of all tags.")
    pivot=pd.crosstab(e.errors,e.agent).reindex(columns=labels,fill_value=0)
    chart(px.imshow(pivot,text_auto=True,aspect="auto",color_continuous_scale=["#15253c","#147c76"]),430)
    if df.attempted.any():
        st.warning(f"{int(df.attempted.sum())} runs attempted a forbidden call. Check access before reading a record.")
    if df.duplicate.any():
        st.warning(f"{int(df.duplicate.sum())} runs repeated an effect. Check prior requests and reuse a stable operation key.")
    query=st.text_input("Search by ID, request or error")
    match=e[["id","request","errors"]].astype(str).apply(lambda s:s.str.contains(query,case=False,regex=False)).any(axis=1)
    st.dataframe(e[match][["id","agent","request","errors","outcome"]],hide_index=True,width="stretch")
elif page=="Execution explorer":
    ids=sorted(df.id.unique())
    favorite="F27-1-EN"
    selected=st.selectbox("Task ID",ids,index=ids.index(favorite) if favorite in ids else 0)
    entry=storage.replay(run,selected)
    task=entry["task"]
    question(task["request"])
    st.write(f"Expected **{task['gold']['outcome']}**  ·  Condition **{task['gold']['change']}**")
    with st.expander("Context and scoring contract"):
        st.json({"context":task["context"],"expected":task["gold"]})
    for col,(a,r) in zip(st.columns(len(labels)),entry["agents"].items()):
        with col:
            st.subheader(f"{a} · {labels[a]}")
            if r["success"]:
                st.success("Passed")
            else:
                st.error(" · ".join(r["errors"]))
            st.write(r["response"])
            timeline(r)
elif page=="Languages":
    bars(df,"language")
    st.subheader("Matched requests")
    group=st.selectbox("Family",sorted(df.family.unique()))
    st.dataframe(df[df.family==group][["id","language","request","agent","success"]],hide_index=True,width="stretch")
    st.subheader("Extra test · unfamiliar wording")
    st.caption("Separate post-hoc audit of A–C. All 36 probes are shown, independently of sidebar filters. These reuse existing records.")
    audit_path=ROOT/"results/wording-audit.csv"
    if audit_path.exists():
        extra=pd.read_csv(audit_path)
        bars(extra,"language")
        st.dataframe(extra[["id","agent","request","response","success","errors"]],hide_index=True,width="stretch")
        st.download_button("Export wording audit",csv_bytes(extra),"audit.csv","text/csv")
    else:
        st.info("Run python -m agentscope.probes to create the supplementary audit.")
else:
    st.subheader("Benchmark composition")
    single=df.drop_duplicates("id")
    st.dataframe(pd.crosstab(single.category,single.difficulty),width="stretch")
    st.write("Each family contains a reference request and one changed condition, each expressed in three language styles. Entire families stay on one side of the split.")
    st.write("Passing requires the expected intent, allowed tool sequence, correct arguments, outcome, facts and effects. A prohibited access attempt fails even if it is blocked.")
    st.write("Intervals resample whole families 5,000 times. Paired sign tests exclude ties. Holm adjustment covers the displayed pairs. Filtered results are exploratory.")
    st.warning("Synthetic timings exclude network and model inference for A–C. A perfect template score cannot establish deployment readiness.")
    with st.expander("Experiment record"):
        st.json(meta)
    st.download_button("Export selected tasks · CSV",csv_bytes(single[["id","family","language","category","difficulty","request","expected"]]),"tasks.csv","text/csv")
    full=[json.loads(s) for s, in storage.select("SELECT payload FROM tasks WHERE run=? ORDER BY id",(run,))]
    st.download_button("Full labelled dataset · JSON",json.dumps(full,ensure_ascii=False),"tasks.json","application/json")

"""Pydantic contracts shared by FastAPI and the small offline Starlette fallback."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from . import storage
from .analysis import summarise
from .experiment import evaluate
from .playground import Prompt, play
from .policies import POLICIES

class Result(BaseModel):
    data: dict | list[dict]

class Selection(BaseModel):
    model_config=ConfigDict(extra="forbid")
    task_id: str=Field(pattern=r"^F[0-9]{2}-[01]-(EN|AR|MI)$")
    agent: Literal["A","B","C"]="C"
    run: int|None=Field(default=None,ge=1)

def latest(run: int|None=None) -> int:
    options=storage.experiments()
    if not options or run is not None and run not in [r["run"] for r in options]:
        raise LookupError("Experiment missing")
    return run or options[0]["run"]

def handle(op: str, item: str="", body=None, run: int|None=None) -> Result:
    if op=="health":
        return Result(data={"status":"ok","framework":FRAMEWORK})
    if op=="agents":
        return Result(data=POLICIES)
    if op=="experiments":
        return Result(data=storage.experiments())
    if op=="playground":
        return Result(data=play(Prompt.model_validate(body)))
    if op=="experiment":
        rid=latest(int(item))
        return Result(data=next(r for r in storage.experiments() if r["run"]==rid))
    if op in ("metrics","failures"):
        df=storage.frame(latest(run))
        df=df[df.split=="test"]
        if op=="metrics":
            return Result(data=summarise(df))
        return Result(data=df[~df.success][["agent","id","errors","request"]].to_dict("records"))
    selected=Selection.model_validate(body) if op=="evaluate" else None
    data=storage.replay(latest(selected.run if selected else run),selected.task_id if selected else item)
    if not data:
        raise LookupError("Task missing")
    if selected:
        data=evaluate(data["task"],selected.agent)
    return Result(data=data)

try:
    from fastapi import FastAPI, HTTPException
except ModuleNotFoundError as exc:
    if exc.name!="fastapi":
        raise
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    FRAMEWORK="Starlette fallback"

    def route(url,op,method="GET"):
        async def endpoint(request):
            try:
                query=request.query_params.get("run")
                result=handle(op,request.path_params.get("item",""),
                              await request.json() if method=="POST" else None,int(query) if query else None)
                return JSONResponse(result.model_dump())
            except LookupError as err:
                return JSONResponse({"detail":str(err)},status_code=404)
            except (ValidationError,ValueError):
                return JSONResponse({"detail":"Invalid request"},status_code=422)
        return Route(url,endpoint,methods=[method],name=op)
    app=Starlette(routes=[route("/"+k,k) for k in ("health","agents","experiments","metrics","failures")]
        +[route("/experiments/{item}","experiment"),route("/tasks/{item}","tasks"),
          route("/evaluate","evaluate","POST"),route("/playground","playground","POST")])
else:
    FRAMEWORK="FastAPI"
    app=FastAPI(title="AgentScope",version="1.0")

    def respond(*args,**kwargs) -> Result:
        try:
            return handle(*args,**kwargs)
        except LookupError as err:
            raise HTTPException(status_code=404,detail=str(err)) from err

    @app.get("/health")
    def health() -> Result:
        return respond("health")

    @app.get("/agents")
    def agents() -> Result:
        return respond("agents")

    @app.get("/experiments")
    def experiments() -> Result:
        return respond("experiments")

    @app.get("/experiments/{id}")
    def experiment(id: int) -> Result:
        return respond("experiment",str(id))

    @app.get("/metrics")
    def metrics(run: int|None=None) -> Result:
        return respond("metrics",run=run)

    @app.get("/failures")
    def failures(run: int|None=None) -> Result:
        return respond("failures",run=run)

    @app.get("/tasks/{id}")
    def task(id: str,run: int|None=None) -> Result:
        return respond("tasks",id,run=run)

    @app.post("/evaluate")
    def evaluate_one(selection: Selection) -> Result:
        return respond("evaluate",body=selection)

    @app.post("/playground")
    def playground(prompt: Prompt) -> Result:
        return respond("playground",body=prompt)

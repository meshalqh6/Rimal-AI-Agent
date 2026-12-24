import json
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .agent import analyze, model_status
from .analysis import validate_policy
from .data import AS_OF, ROOT, VERIFIED, db, init_db, invoices


def proposal_key(tool, proposal):
    rows = sorted(json.dumps(row, sort_keys=True) for row in proposal["rows"])
    return tool, proposal["action"], tuple(sorted(proposal["candidates"])), tuple(rows)


def reconcile_approvals():
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        canonical = {}
        rows = connection.execute("""
            SELECT id, tool, proposal, status FROM approvals
            WHERE status != 'Superseded' ORDER BY status = 'Pending', id
        """)
        for row in rows.fetchall():
            key = proposal_key(row["tool"], json.loads(row["proposal"]))
            existing = canonical.setdefault(key, row["id"])
            if row["status"] == "Pending" and existing != row["id"]:
                connection.execute("UPDATE approvals SET status='Superseded' WHERE id=?", (row["id"],))
                connection.execute("INSERT INTO audit(event,detail) VALUES (?,?)",
                                   ("Duplicate request superseded", f"Request #{row['id']} matches request #{existing}."))


@asynccontextmanager
async def lifespan(_app):
    init_db()
    reconcile_approvals()
    yield


app = FastAPI(title="Rimal AP Intelligence Agent", lifespan=lifespan)


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=1000)
    scenario: Literal["jeddah", "discounts", "eastern"] | None = None
    previous_run: int | None = None

    @field_validator("prompt", mode="before")
    @classmethod
    def strip_prompt(cls, value):
        return value.strip() if isinstance(value, str) else value


class Decision(BaseModel):
    decision: Literal["Approved", "Rejected"]
    reviewer: str = Field(min_length=2, max_length=80)
    note: str = Field(min_length=3, max_length=500)
    confirmed: Literal[True]

    @field_validator("reviewer", "note", mode="before")
    @classmethod
    def strip_fields(cls, value):
        return value.strip() if isinstance(value, str) else value


@app.get("/api/status")
def status():
    return model_status()


@app.get("/api/dashboard")
def dashboard():
    with db() as connection:
        return {"verified": VERIFIED, "sample": invoices(connection), "as_of": AS_OF}


@app.post("/api/chat", status_code=201)
def run_chat(request: ChatRequest):
    with db() as connection:
        rows = invoices(connection)
        prior = connection.execute("SELECT result FROM runs WHERE id = ?", (request.previous_run,)).fetchone()
    prior_tools = [item["tool"] for item in json.loads(prior["result"])["analyses"]] if prior else []
    output = analyze(request.prompt, request.scenario, rows, prior_tools)
    with db() as connection:
        run = connection.execute("INSERT INTO runs(prompt,result) VALUES (?,?)",
                                 (request.prompt, json.dumps(output))).lastrowid
        if output["analyses"]:
            connection.execute("INSERT INTO audit(event,detail) VALUES (?,?)",
                               ("Analysis completed", f"Run #{run} · {output['engine']} · " +
                                ", ".join(item["label"] for item in output["analyses"])))
        for item in output["analyses"]:
            if not output.get("follow_up") and item.get("policy", {}).get("eligible"):
                proposal = {key: item[key] for key in ("label", "action", "policy", "candidates", "rows")}
                key = proposal_key(item["tool"], proposal)
                existing = connection.execute(
                    "SELECT proposal FROM approvals WHERE tool=? AND status != 'Superseded'",
                    (item["tool"],),
                )
                if any(proposal_key(item["tool"], json.loads(row["proposal"])) == key for row in existing):
                    continue
                approval = connection.execute("INSERT INTO approvals(run_id,tool,proposal) VALUES (?,?,?)",
                                              (run, item["tool"], json.dumps(proposal))).lastrowid
                connection.execute("INSERT INTO audit(event,detail) VALUES (?,?)",
                                   ("Human review requested", f"Request #{approval} · {item['label']} · simulation only"))
    return {"id": run, "prompt": request.prompt, **output}


@app.get("/api/runs")
def runs():
    with db() as connection:
        records = connection.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 30").fetchall()
        return [{"id": row["id"], "prompt": row["prompt"], "created_at": row["created_at"],
                 **json.loads(row["result"])} for row in reversed(records)]


@app.get("/api/governance")
def governance():
    with db() as connection:
        approvals = [dict(row) for row in connection.execute(
            "SELECT * FROM approvals WHERE status != 'Superseded' ORDER BY id DESC"
        )]
        for item in approvals:
            item["proposal"] = json.loads(item["proposal"])
        audit = [dict(row) for row in connection.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]
        return {"approvals": approvals, "audit": audit}


@app.post("/api/approvals/{approval_id}")
def decide(approval_id: int, request: Decision):
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Review request not found.")
        if row["status"] != "Pending":
            raise HTTPException(409, "A final decision already exists.")
        if request.decision == "Approved":
            proposal = json.loads(row["proposal"])
            if not validate_policy(row["tool"], proposal["candidates"], invoices(connection))["eligible"]:
                raise HTTPException(409, "The proposal failed policy revalidation.")
        connection.execute(
            "UPDATE approvals SET status=?, reviewer=?, note=?, reviewed_at=CURRENT_TIMESTAMP WHERE id=?",
            (request.decision, request.reviewer, request.note, approval_id),
        )
        connection.execute("INSERT INTO audit(event,detail) VALUES (?,?)",
                           (f"Simulation {request.decision.lower()}",
                            f"Request #{approval_id} · {request.reviewer} · {request.note}"))
    return {"id": approval_id, "status": request.decision, "simulation_only": True}


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

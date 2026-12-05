#!/usr/bin/env python3
"""Read-only local dashboard API over the evidence ledger (state/ledger.sqlite3).

Serves index.html plus GET /api/portfolio, /api/history?font_id=..., /api/artifact/<sha256>.
Standard library only. Binds to loopback; opens the database read-only; has no write or approval
endpoints. It reports what the ledger holds, and never decides approval: a gate passes only when the
ledger holds a matching human APPROVE decision (or, for automated validation, when the latest run has no
unwaived FAIL/ERROR). Waiver logic is the ledger's own (tools/ledger.py open_findings).
"""
import argparse, json, re, sqlite3, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
import ledger  # noqa: E402  (read-only helpers: open_findings, fb_version)

PROFILE = json.loads((HERE / "profile.json").read_text())
STAGE_LABELS = {"build": "Build (static + variable)", "binaries": "Binary integrity and metrics", "legacy-tests": "Legacy regression suite",
                "ots": "OpenType Sanitizer", "vf-static-tolerance": "Static vs VF tolerance", "shaping-matrix": "Shaping matrix (old vs new)"}


def db():
    con = sqlite3.connect(f"file:{ledger.DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def one(con, q, a=()):
    r = con.execute(q, a).fetchone()
    return r[0] if r else None


def stage_label(stage):
    if stage in STAGE_LABELS: return STAGE_LABELS[stage]
    m = re.match(r"fontbakery-(\w+)-(\w+)$", stage)
    return f"FontBakery {m.group(1)} ({m.group(2)})" if m else stage


def counts(con, run):
    return {r["status"]: r["n"] for r in con.execute("SELECT status,n FROM run_check_summary WHERE run_id=?", (run,))}


def snapshot(con, run, with_detail=True):
    r = con.execute("SELECT r.*,rev.label,rev.kind rkind,rev.source_sha256,f.slug,f.name fname,f.id fid FROM runs r JOIN revisions rev ON rev.id=r.revision_id JOIN families f ON f.id=r.family_id WHERE r.id=?", (run,)).fetchone()
    chk = counts(con, run)
    findings = ledger.open_findings(con, run)
    unwaived_bad = sum(1 for c, codes, w in findings if c["status"] in ("FAIL", "ERROR") and not w)
    unwaived_warn = sum(1 for c, codes, w in findings if c["status"] == "WARN" and not w)
    waived = sum(1 for c, codes, w in findings if w)
    passes = {p["stage"]: p for p in con.execute("SELECT * FROM latest_passes WHERE run_id=? ORDER BY id", (run,))}
    out = {"font_id": r["slug"], "family": r["fname"], "profile": PROFILE["profile"], "revision": f'{r["label"]} ({r["rkind"].lower()})',
           "baseline": one(con, "SELECT label FROM revisions WHERE family_id=? AND kind='BASELINE' ORDER BY id LIMIT 1", (r["fid"],)) or "Not assigned",
           "run_id": str(run), "reported_at": r["finished_at"] or r["started_at"], "agent": "ledger.py (recorded run)", "state": r["state"], "checks": chk,
           "summary": f"{r['intent']}. {sum(chk.values())} checks recorded: {unwaived_bad} unwaived FAIL/ERROR, {unwaived_warn} unwaived WARN, {waived} findings waived by the owner.",
           "policy_sha256": None, "source_sha256": r["source_sha256"]}
    if not with_detail:
        return out
    stages = []
    for stage, p in passes.items():
        mine = [(c, w) for c, codes, w in findings if c["stage"] == stage]
        if any(c["status"] in ("FAIL", "ERROR") and not w for c, w in mine) or p["state"] in ("ERROR",): state, note = "FAIL", "unwaived failures: " + str(sum(1 for c, w in mine if c["status"] in ("FAIL", "ERROR") and not w))
        elif any(c["status"] == "WARN" and not w for c, w in mine): state, note = "WARN", "unwaived warnings"
        elif p["state"] in ("INTERRUPTED", "RUNNING"): state, note = p["state"], "did not finish"
        else:
            nw = sum(1 for c, w in mine if w)
            state, note = "PASS", (f"{nw} findings waived by the owner (raw FAIL/WARN kept in the ledger)" if nw else (p["summary"] or ""))
        stages.append({"id": stage, "label": stage_label(stage), "required": True, "state": state, "note": note})
    for ps in PROFILE["planned_stages"]:
        if ps["id"] not in passes:
            stages.append({"id": ps["id"], "label": ps["label"], "required": ps.get("required", True), "state": "NOT_RUN", "note": "No evidence recorded"})
    out["stages"] = stages
    auto_ok = unwaived_bad == 0 and not any(s["state"] in ("FAIL", "INTERRUPTED") for s in stages if s["id"] in passes)
    gates = []
    for g in PROFILE["gates"]:
        k = g["kind"]
        if k == "auto":
            gates.append({"label": g["label"], "required": True, "state": "PASS" if auto_ok else "FAIL",
                          "note": "No unwaived FAIL/ERROR in this run." if auto_ok else f"{unwaived_bad} unwaived FAIL/ERROR in this run; waivers must be recorded by the owner."})
        elif k == "stage":
            ok = g["stage"] in passes
            gates.append({"label": g["label"], "required": g.get("required", True), "state": "PASS" if ok else "PENDING", "note": "Evidence recorded." if ok else "No evidence recorded; not a release gate. Reports are welcome as GitHub issues."})
        elif k == "approve" and g["scope"] == "release":
            rel = con.execute("SELECT rl.id,rl.version,rl.manifest_sha256,d.actor,d.created_at FROM releases rl JOIN decisions d ON d.id=rl.approved_decision_id WHERE rl.run_id=? AND rl.family_id=?", (run, r["fid"])).fetchone()
            other = None if rel else con.execute("SELECT rl.version FROM releases rl WHERE rl.family_id=? ORDER BY rl.id DESC LIMIT 1", (r["fid"],)).fetchone()
            gates.append({"label": g["label"], "required": g.get("required", True), "state": "PASS" if rel else "PENDING",
                          "note": (f"Release {rel['version']} approved by {rel['actor']} on {rel['created_at']}, bound to manifest {rel['manifest_sha256'][:12]}." if rel else
                                   f"Release {other['version']} was approved for a different run; this run has no release approval." if other else "No release recorded.")})
        elif k == "approve":
            q = "SELECT id,actor,created_at,subject_sha256 FROM effective_decisions WHERE kind='APPROVE' AND actor_type='human' AND scope=? AND family_id=?"
            d = con.execute(q + " AND subject_type='revision' AND subject_sha256=? ORDER BY id DESC LIMIT 1", (g["scope"], r["fid"], r["source_sha256"])).fetchone()
            other = None if d else con.execute(q + " ORDER BY id DESC LIMIT 1", (g["scope"], r["fid"])).fetchone()
            note = (f"Human APPROVE decision {d['id']} by {d['actor']} on {d['created_at']}, bound to this revision's source hash." if d else
                    f"Approved earlier (decision {other['id']}) for a different revision; this revision needs its own approval." if other else
                    "No human APPROVE decision recorded in the ledger.")
            gates.append({"label": g["label"], "required": g.get("required", True), "state": "PASS" if d else "PENDING", "note": note})
        elif k == "event":
            done = con.execute("SELECT created_at FROM events WHERE family_id=? AND kind=? ORDER BY id DESC LIMIT 1", (r["fid"], g["event"])).fetchone()
            pend = con.execute("SELECT created_at,payload_json FROM events WHERE family_id=? AND kind=? ORDER BY id DESC LIMIT 1", (r["fid"], g["pending_event"])).fetchone()
            gates.append({"label": g["label"], "required": False, "state": "PASS" if done else "PENDING",
                          "note": f"Registered ({done['created_at']})." if done else (f"Requested {json.loads(pend['payload_json']).get('sent_on')}; awaiting reply (owner-reported)." if pend else "Not requested.")})
    out["gates"] = gates
    out["requirements"] = PROFILE["requirements"]
    val = []
    for c in con.execute("""SELECT lc.status,lc.message,d.check_key,
                            (SELECT value FROM measurements m WHERE m.check_id=lc.id AND m.name='cases_reported') cases
                            FROM latest_checks lc JOIN check_defs d ON d.id=lc.check_def_id WHERE lc.run_id=? AND d.tool='project' AND d.check_key LIKE 'legacy.%' ORDER BY d.check_key""", (run,)):
        val.append({"label": c["check_key"].replace("legacy.", ""), "state": c["status"], "count": int(c["cases"] or 0), "note": (c["message"] or "")[:140]})
    for stage in ("ots", "vf-static-tolerance", "shaping-matrix"):
        if stage in passes:
            n = one(con, "SELECT count(*) FROM latest_checks WHERE run_id=? AND stage=?", (run, stage))
            val.append({"label": stage_label(stage), "state": passes[stage]["state"], "count": n, "note": (one(con, "SELECT message FROM latest_checks WHERE run_id=? AND stage=? LIMIT 1", (run, stage)) or "").splitlines()[-1][:140] if n else ""})
    for stage, p in passes.items():
        if stage.startswith("fontbakery-"):
            n = one(con, "SELECT count(*) FROM latest_checks WHERE run_id=? AND stage=?", (run, stage))
            st = next(s["state"] for s in stages if s["id"] == stage)
            val.append({"label": stage_label(stage), "state": st, "count": n, "note": f"{p['summary']}"[:140]})
    out["validation"] = val
    groups = {}
    for c, codes, w in findings:
        code = next((x for x in codes if x), "")
        key = (c["check_key"], code, c["status"], w)
        groups.setdefault(key, []).append(c)
    fl = []
    for (key, code, status, w), cs in sorted(groups.items(), key=lambda kv: (kv[0][3], kv[0][2] != "FAIL", kv[0][0])):
        action = "Needs an owner decision (waive or fix)."
        if w:
            d = con.execute("SELECT reason,actor FROM effective_decisions WHERE kind='WAIVE' AND check_def_id=? AND subject_sha256=? AND scope=? LIMIT 1", (cs[0]["check_def_id"], cs[0]["sha256"], f"waiver:{code or 'nocode'}")).fetchone()
            reason = re.sub(r"\s*\[msg:[0-9a-f]+\]|\s*\(carried forward[^)]*\)", "", d["reason"]).strip() if d else ""
            action = f"Waived by {d['actor']}: {reason}" if d else "Waived."
        fl.append({"severity": "MAJOR" if status in ("FAIL", "ERROR") else "MINOR", "title": f"{key}{' [' + code + ']' if code else ''}: {len({c['filename'] for c in cs})} file(s)",
                   "state": "WAIVED" if w else status, "action": action})
    out["findings"] = fl
    arts = []
    for a in con.execute("SELECT a.filename,a.role,a.sha256 FROM artifacts a JOIN passes p ON p.id=a.pass_id WHERE p.run_id=? AND a.role='font' ORDER BY a.filename", (run,)):
        arts.append({"name": a["filename"], "role": a["role"], "sha256": a["sha256"], "url": f"/api/artifact/{a['sha256']}"})
    out["artifacts"] = arts
    return out


def latest_run(con, fid):
    return one(con, "SELECT id FROM runs WHERE family_id=? AND state NOT IN ('INTERRUPTED','CANCELLED') ORDER BY id DESC LIMIT 1", (fid,)) or one(con, "SELECT id FROM runs WHERE family_id=? ORDER BY id DESC LIMIT 1", (fid,))


def portfolio():
    con = db()
    fonts = []
    for f in con.execute("SELECT id FROM families ORDER BY id"):
        run = latest_run(con, f["id"])
        if run: fonts.append(snapshot(con, run))
    return {"fonts": fonts}


def history(font_id):
    con = db(); fid = one(con, "SELECT id FROM families WHERE slug=?", (font_id,))
    rows = []
    for r in con.execute("SELECT r.id FROM runs r WHERE r.family_id=? ORDER BY r.id DESC LIMIT 200", (fid,)):
        s = snapshot(con, r["id"], with_detail=False)
        rows.append({"received_at": s["reported_at"], "revision": s["revision"], "run_id": s["run_id"], "state": s["state"], "checks": s["checks"], "summary": s["summary"]})
    return rows


class Handler(BaseHTTPRequestHandler):
    server_version = "FontworksLedger/1"

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), fmt % a))

    def send(self, code, body, ctype="application/json; charset=utf-8", extra=()):
        if isinstance(body, (dict, list)): body = json.dumps(body).encode()
        elif isinstance(body, str): body = body.encode()
        self.send_response(code)
        for k, v in (("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                     ("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; font-src 'self'; img-src 'self' data:; frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"), ("X-Frame-Options", "SAMEORIGIN"), *extra):
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):   # blocks DNS-rebinding reads
            return self.send(403, {"error": "host not allowed"})
        u = urlparse(self.path)
        try:
            if u.path in ("/", "/index.html"):
                return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/specimen":
                return self.send(200, (HERE / "specimen.html").read_bytes(), "text/html; charset=utf-8")
            m = re.fullmatch(r"/api/proof/([1-9])", u.path)
            if m:
                con = db(); fid = one(con, "SELECT id FROM families ORDER BY id LIMIT 1"); run = latest_run(con, fid)
                files = sorted((ROOT / "runs" / str(run) / "proofs").glob(f"{m.group(1)}-*.png")) if run else []
                if not files: return self.send(404, {"error": "no proof sheet"})
                return self.send(200, files[0].read_bytes(), "image/png")
            if u.path == "/api/portfolio":
                return self.send(200, portfolio())
            if u.path == "/api/history":
                return self.send(200, history(parse_qs(u.query).get("font_id", [""])[0]))
            m = re.fullmatch(r"/api/artifact/([0-9a-f]{64})", u.path)
            if m:
                con = db(); b = con.execute("SELECT data,media_type FROM blobs WHERE sha256=?", (m.group(1),)).fetchone()
                if not b: return self.send(404, {"error": "no such blob"})
                row = con.execute("SELECT filename FROM artifacts WHERE sha256=? ORDER BY id LIMIT 1", (m.group(1),)).fetchone()
                fname = re.sub(r"[^A-Za-z0-9._-]", "_", row["filename"]) if row else m.group(1)[:12] + ".bin"
                return self.send(200, bytes(b["data"]), "application/octet-stream", (("Content-Disposition", f'attachment; filename="{fname}"'),))
        except sqlite3.Error as e:
            return self.send(503, {"error": f"ledger unavailable: {e}"})
        self.send(404, {"error": "not found"})

    def do_POST(self): self.send(405, {"error": "read-only"})
    do_PUT = do_DELETE = do_PATCH = do_POST


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8765); a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"Fontworks ledger dashboard on http://127.0.0.1:{a.port} (read-only; ledger {ledger.DB})", flush=True)
    srv.serve_forever()

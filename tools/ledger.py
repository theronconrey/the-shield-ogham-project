#!/usr/bin/env python3
"""Shield Ogham evidence ledger: migration runner, revision importer, run recorder, status and waivers.

Standard library only. Database: state/ledger.sqlite3 (gitignored). Schema: migrations/NNNN_*.sql.
Waivers (and any APPROVE) are recorded only from an interactive terminal by a person: this tool
refuses to write them when stdin is not a TTY, so an agent cannot create one.
"""
import argparse, getpass, hashlib, json, os, platform, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "state" / "ledger.sqlite3"
MIGRATIONS = ROOT / "migrations"
FB_VENV = ROOT / ".venv-fontbakery"
FB = FB_VENV / "bin" / "fontbakery"
PLACEHOLDER = "'<filled by migration runner>'"
SKIP_DIRS = {"__pycache__", "dist", ".git"}


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def connect(create=False):
    if not DB.exists() and not create:
        sys.exit(f"no database at {DB}; run: tools/ledger.py init")
    DB.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=5000")
    return con


def one(con, q, a=()):
    r = con.execute(q, a).fetchone()
    return r[0] if r else None


def blob(con, data: bytes, media="application/octet-stream"):
    h = sha(data)
    con.execute("INSERT OR IGNORE INTO blobs(sha256,media_type,byte_count,data) VALUES(?,?,?,?)", (h, media, len(data), data))
    return h


# ---------------------------------------------------------------- migrations
def cmd_init(args):
    con = connect(create=True)
    have = one(con, "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'")
    applied = {r["version"]: r["sha256"] for r in con.execute("SELECT version,sha256 FROM schema_migrations")} if have else {}
    for f in sorted(MIGRATIONS.glob("[0-9][0-9][0-9][0-9]_*.sql")):
        version = int(f.name[:4]); raw = f.read_bytes(); digest = sha(raw)
        if version in applied:
            if applied[version] != digest:
                sys.exit(f"migration {f.name} was changed after it was applied (recorded {applied[version][:12]}, file {digest[:12]}); migrations are immutable")
            print(f"migration {f.name}: already applied")
            continue
        text = raw.decode()
        if PLACEHOLDER not in text:
            sys.exit(f"{f.name}: missing sha placeholder in its schema_migrations insert")
        con.executescript(text.replace(PLACEHOLDER, f"'{digest}'"))
        con.execute("PRAGMA foreign_keys=ON")
        print(f"migration {f.name}: applied ({digest[:12]})")
    bad = con.execute("PRAGMA foreign_key_check").fetchall()
    print("foreign_key_check:", "ok" if not bad else f"{len(bad)} violations")
    print("integrity_check:", one(con, "PRAGMA integrity_check"))


# ---------------------------------------------------------------- revisions
def manifest(tree: Path):
    items = []
    for p in sorted(tree.rglob("*")):
        rel = p.relative_to(tree)
        if p.is_file() and not (set(rel.parts) & SKIP_DIRS) and p.suffix != ".pyc":
            items.append((rel.as_posix(), p.read_bytes()))
    return items


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()


def cmd_import(args):
    con = connect()
    tree = Path(args.path).resolve()
    items = manifest(tree)
    src = sha("".join(f"{sha(d)}  {p}\n" for p, d in items).encode())
    fam = con.execute("SELECT id FROM families WHERE slug=?", (args.family,)).fetchone()
    if not fam:
        if not args.family_name:
            sys.exit("new family: pass --family-name")
        con.execute("INSERT INTO families(slug,name) VALUES(?,?)", (args.family, args.family_name))
        fam = con.execute("SELECT id FROM families WHERE slug=?", (args.family,)).fetchone()
    fam = fam["id"]
    existing = con.execute("SELECT id,source_sha256 FROM revisions WHERE family_id=? AND label=?", (fam, args.label)).fetchone()
    if existing:
        if existing["source_sha256"] == src:
            print(f"revision {args.label}: already imported, identical ({src[:12]})"); return
        sys.exit(f"revision {args.label} exists with a different source hash; revisions are immutable, use a new label")
    parent = one(con, "SELECT id FROM revisions WHERE family_id=? AND label=?", (fam, args.parent)) if args.parent else None
    if args.parent and parent is None:
        sys.exit(f"unknown parent revision {args.parent}")
    rel = tree.relative_to(ROOT)
    dirty = bool(git("status", "--porcelain", "--", str(rel)))
    commit = None if dirty else git("log", "-1", "--format=%H", "--", str(rel))
    note = (args.note or "") + (" [tree had uncommitted changes; git_commit not recorded]" if dirty else "")
    con.execute("BEGIN")
    try:
        rid = con.execute("INSERT INTO revisions(family_id,label,parent_id,kind,git_commit,source_sha256,note) VALUES(?,?,?,?,?,?,?)",
                          (fam, args.label, parent, args.kind, commit, src, note.strip() or None)).lastrowid
        for p, d in items:
            con.execute("INSERT INTO revision_files VALUES(?,?,?)", (rid, p, blob(con, d)))
        con.execute("INSERT INTO events(family_id,actor,actor_type,kind,payload_json) VALUES(?,?,?,?,?)",
                    (fam, "ledger.py", "system", "revision.imported", json.dumps({"label": args.label, "files": len(items), "source_sha256": src, "git_commit": commit})))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK"); raise
    print(f"revision {args.label}: imported {len(items)} files, source {src[:12]}, git {commit and commit[:9]}")


# ---------------------------------------------------------------- toolchain
def run_out(argv, **kw):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=60, **kw)
        return (p.stdout + p.stderr).strip()
    except Exception as e:
        return f"unavailable: {e}"


def rpm_version(name):
    out = run_out(["rpm", "-q", "--qf", "%{VERSION}-%{RELEASE}", name])
    return None if "not installed" in out or out.startswith("unavailable") else out


def toolchain(con):
    import fontTools, PIL, numpy, shapely
    tools = {  # tool: (version, origin, path)
        "python3": (platform.python_version(), "rpm", sys.executable),
        "fonttools": (fontTools.version, "rpm", None),
        "shapely": (shapely.__version__, "rpm", None),
        "pillow": (PIL.__version__, "rpm", None),
        "numpy": (numpy.__version__, "rpm", None),
        "ots-sanitize": (rpm_version("opentype-sanitizer") or "unknown", "rpm", shutil.which("ots-sanitize")),
        "hb-shape": (run_out(["hb-shape", "--version"]).splitlines()[0] if shutil.which("hb-shape") else "absent", "rpm", shutil.which("hb-shape")),
    }
    py = FB_VENV / "bin" / "python"
    if py.exists():
        for pkg, key in (("fontbakery", "fontbakery"), ("fonttools", "fontbakery-venv-fonttools"), ("opentype-sanitizer", "fontbakery-venv-ots")):
            v = run_out([str(py), "-c", f"import importlib.metadata as m;print(m.version('{pkg}'))"])
            tools[key] = (v, "venv", str(py))
    snap = {"tools": {k: v[0] for k, v in sorted(tools.items())}, "os": run_out(["sh", "-c", ". /etc/os-release; echo $PRETTY_NAME"]),
            "kernel": platform.release(), "env": {"TZ": "UTC", "SOURCE_DATE_EPOCH": "0"}}
    text = json.dumps(snap, sort_keys=True)
    h = sha(text.encode())
    con.execute("INSERT OR IGNORE INTO toolchains(sha256,snapshot_json) VALUES(?,?)", (h, text))
    tid = one(con, "SELECT id FROM toolchains WHERE sha256=?", (h,))
    for k, (v, origin, path) in tools.items():
        con.execute("INSERT OR IGNORE INTO tool_versions VALUES(?,?,?,?,?)", (tid, k, v, path, origin))
    return tid, {k: v[0] for k, v in tools.items()}


# ---------------------------------------------------------------- recorder
class Recorder:
    def __init__(self, con, run_id, work, env):
        self.con, self.run, self.work, self.env, self.defs = con, run_id, work, env, {}

    def cdef(self, tool, key, title=None):
        self.con.execute("INSERT OR IGNORE INTO check_defs(tool,check_key,title) VALUES(?,?,?)", (tool, key, title))
        return one(self.con, "SELECT id FROM check_defs WHERE tool=? AND check_key=?", (tool, key))

    def begin(self, stage, input_sha):
        return self.con.execute("INSERT INTO passes(run_id,stage,attempt,state,input_sha256,started_at) VALUES(?,?,1,'RUNNING',?,?)",
                                (self.run, stage, input_sha, now())).lastrowid

    def end(self, pid, summary=""):
        counts = {r["status"]: r["n"] for r in self.con.execute("SELECT status,count(*) n FROM checks WHERE pass_id=? GROUP BY status", (pid,))}
        state = "FAIL" if counts.get("FAIL") or counts.get("ERROR") else "WARN" if counts.get("WARN") else "PASS"
        self.con.execute("UPDATE passes SET state=?,summary=?,finished_at=? WHERE id=?", (state, summary or json.dumps(counts, sort_keys=True), now(), pid))
        return state

    def cmd(self, pid, seq, argv, cwd, timeout=900):
        t0 = now()
        env = dict(os.environ, TZ="UTC", SOURCE_DATE_EPOCH="0", PYTHONUNBUFFERED="1")
        try:
            p = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
            rc, out, err, to = p.returncode, p.stdout, p.stderr, 0
        except subprocess.TimeoutExpired as e:
            rc, out, err, to = None, e.stdout or b"", e.stderr or b"", 1
        cid = self.con.execute("INSERT INTO commands(pass_id,seq,argv_json,cwd,env_json,started_at,finished_at,exit_code,timeout_seconds,timed_out) VALUES(?,?,?,?,?,?,?,?,?,?)",
                               (pid, seq, json.dumps([str(a) for a in argv]), str(cwd), json.dumps({"TZ": "UTC", "SOURCE_DATE_EPOCH": "0"}), t0, now(), rc, timeout, to)).lastrowid
        for i, (s, d) in enumerate((("stdout", out), ("stderr", err))):
            self.con.execute("INSERT INTO command_output(command_id,seq,stream,data) VALUES(?,?,?,?)", (cid, i, s, d))
        return rc, out.decode(errors="replace"), err.decode(errors="replace")

    def check(self, pid, tool, key, status, title=None, artifact=None, case="", message="", actual=None, measures=None):
        cid = self.con.execute("INSERT INTO checks(pass_id,check_def_id,subject_artifact_id,case_key,status,actual_json,message) VALUES(?,?,?,?,?,?,?)",
                               (pid, self.cdef(tool, key, title), artifact, case, status, json.dumps(actual, sort_keys=True) if actual is not None else None, (message or "")[:2000])).lastrowid
        for k, (v, u) in (measures or {}).items():
            self.con.execute("INSERT INTO measurements VALUES(?,?,?,?)", (cid, k, float(v), u))
        return cid

    def artifact(self, pid, role, path: Path, fmt, face=None, style=None):
        data = path.read_bytes()
        return self.con.execute("INSERT INTO artifacts(pass_id,role,filename,sha256,format,style,face_id) VALUES(?,?,?,?,?,?,?)",
                                (pid, role, path.name, blob(self.con, data, "font/ttf" if role == "font" else "application/octet-stream"), fmt, style, face)).lastrowid


def face_for(con, fam, path: Path):
    stem = path.stem.replace("ModernCompactShieldOgham", "").lstrip("-") or "TTC"
    if path.suffix == ".ttc":
        slug, kind = "TTC", "collection"
    elif "VF" in path.stem:
        slug, kind = "VF", "variable"
    else:
        slug, kind = stem, "static"
    con.execute("INSERT OR IGNORE INTO faces(family_id,slug,name,kind) VALUES(?,?,?,?)", (fam, slug, slug, kind))
    return one(con, "SELECT id FROM faces WHERE family_id=? AND slug=?", (fam, slug)), kind


def fb_check_key(raw):
    m = re.search(r"<FontBakeryCheck:([^>]+)>", json.dumps(raw))
    return m.group(1) if m else str(raw)


def record_fontbakery(rec, pid, jpath: Path, arts, rc, group, profile):
    if not jpath.exists():
        rec.check(pid, "project", "fontbakery.ran", "ERROR", "FontBakery produced a JSON report", message=f"no JSON; exit {rc}")
        return
    data = json.loads(jpath.read_text())
    res = data["result"]
    rec.check(pid, "project", "fontbakery.ran", "PASS", "FontBakery produced a JSON report", actual={"exit_code": rc, "result": res},
              message=f"{group}/{profile}: " + ", ".join(f"{k}={v}" for k, v in sorted(res.items()) if v),
              measures={f"n_{k}": (v, "checks") for k, v in res.items() if k != "(not finished)"})
    for s in data["sections"]:
        for c in s["checks"]:
            status = c["result"] if c["result"] in ("PASS", "FAIL", "WARN", "SKIP", "INFO", "ERROR") else "ERROR"
            codes = sorted({str(l["message"].get("code") or "nocode") for l in c.get("logs", []) if isinstance(l.get("message"), dict)})
            msg = "; ".join(f'{l["status"]}:{l["message"].get("code", "")}: {l["message"].get("message", "")}' if isinstance(l["message"], dict) else f'{l["status"]}: {l["message"]}' for l in c.get("logs", []))
            fn = c.get("filename")
            rec.check(pid, "fontbakery", fb_check_key(c["key"]), status, c.get("description"), artifact=arts.get(fn), case=f"file={fn}" if fn else "",
                      message=msg, actual={"codes": codes, "logs": c.get("logs", [])})


def cmd_run(args):
    con = connect()
    rev = con.execute("SELECT r.*,f.slug fslug FROM revisions r JOIN families f ON f.id=r.family_id WHERE f.slug=? AND r.label=?", (args.family, args.revision)).fetchone()
    if not rev:
        sys.exit("unknown family/revision; import it first")
    tc, versions = toolchain(con)
    run = con.execute("INSERT INTO runs(family_id,revision_id,toolchain_id,intent,state) VALUES(?,?,?,?, 'RUNNING')",
                      (rev["family_id"], rev["id"], tc, args.intent)).lastrowid
    work = ROOT / "runs" / str(run) / "work"
    work.mkdir(parents=True)
    for r in con.execute("SELECT path,sha256 FROM revision_files WHERE revision_id=?", (rev["id"],)):
        dest = work / r["path"]; dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(one(con, "SELECT data FROM blobs WHERE sha256=?", (r["sha256"],)))
    con.execute("INSERT INTO events(family_id,run_id,actor,actor_type,kind,payload_json) VALUES(?,?,?,?,?,?)",
                (rev["family_id"], run, "ledger.py", "system", "run.started", json.dumps({"revision": args.revision, "work": str(work)})))
    rec = Recorder(con, run, work, versions)
    isha = rev["source_sha256"]
    print(f"run {run}: {args.family} {args.revision} (source {isha[:12]}), work dir {work}")

    # 1. build
    pid = rec.begin("build", isha); ok = True
    for seq, script in enumerate(("build.py", "variable.py"), 1):
        rc, out, err = rec.cmd(pid, seq, ["python3", "-u", script], work)
        rec.check(pid, "project", f"exit.{script}", "PASS" if rc == 0 else "FAIL", f"{script} exits 0", actual={"exit_code": rc}, message=(out.strip().splitlines() or [""])[-1][:200] if rc == 0 else err[-500:])
        ok &= rc == 0
    print("build:", rec.end(pid))
    if not ok:
        con.execute("UPDATE runs SET state='FAILED',finished_at=? WHERE id=?", (now(), run)); sys.exit("build failed; run recorded as FAILED")

    # 2. binaries
    pid = rec.begin("binaries", isha); arts = {}; statics, vf = [], None
    from fontTools.ttLib import TTFont
    for f in sorted((work / "dist").iterdir()):
        if f.suffix in (".ttf", ".ttc"):
            face, kind = face_for(con, rev["family_id"], f)
            fmt = {"collection": "ttc", "variable": "vf-ttf", "static": "static-ttf"}[kind]
            arts[f.name] = rec.artifact(pid, "font", f, fmt, face, f.stem)
            if kind == "static": statics.append(f)
            elif kind == "variable": vf = f
        else:
            rec.artifact(pid, "report", f, f.suffix.lstrip("."))
    for name, aid in arts.items():
        if name.endswith(".ttc"): continue
        t = TTFont(work / "dist" / name); o = t["OS/2"]
        rec.check(pid, "fonttools", "metrics", "PASS", "binary parses; key metrics", artifact=aid, case=f"file={name}", message="parsed", measures={
            "num_glyphs": (t["maxp"].numGlyphs, "glyphs"), "cmap_entries": (len(t.getBestCmap()), "codepoints"), "units_per_em": (t["head"].unitsPerEm, "units"),
            "font_revision": (float(t["head"].fontRevision), ""), "hhea_ascent": (t["hhea"].ascent, "units"), "hhea_descent": (t["hhea"].descent, "units"),
            "os2_version": (o.version, ""), "fs_selection": (o.fsSelection, ""), "us_win_ascent": (o.usWinAscent, "units"), "us_win_descent": (o.usWinDescent, "units"),
            "typo_ascender": (o.sTypoAscender, "units"), "typo_descender": (o.sTypoDescender, "units"), "mac_name_records": (sum(n.platformID == 1 for n in t["name"].names), "records")})
    print("binaries:", rec.end(pid, f"{len(arts)} binaries"))

    # 3. legacy tests
    pid = rec.begin("legacy-tests", isha)
    for seq, t in enumerate(sorted(p.name for p in work.glob("test_*.py")), 1):
        rc, out, err = rec.cmd(pid, seq, ["python3", "-u", t], work)
        first = next((l for l in out.splitlines() if l.startswith(("PASS", "FAIL"))), "")
        st = "PASS" if rc == 0 and first.startswith("PASS") else "FAIL"
        m = re.search(r"PASS: (\d+) ", first)
        rec.check(pid, "project", f"legacy.{t[:-3]}", st, f"{t} (summary line only)", actual={"exit_code": rc}, message=(first or err[-300:])[:300],
                  measures={"cases_reported": (int(m.group(1)), "cases")} if m else None)
    print("legacy-tests:", rec.end(pid))

    # 4. OTS
    pid = rec.begin("ots", isha)
    for seq, (name, aid) in enumerate(arts.items(), 1):
        rc, out, err = rec.cmd(pid, seq, ["ots-sanitize", str(work / "dist" / name), os.devnull], work)
        rec.check(pid, "ots", "sanitize", "PASS" if rc == 0 else "FAIL", "OTS accepts the file", artifact=aid, case=f"file={name}", actual={"exit_code": rc}, message=(out + err).strip()[:500])
    print("ots:", rec.end(pid))

    # 4b. static vs VF tolerance, and shaping against an earlier recorded run
    pid = rec.begin("vf-static-tolerance", isha)
    rc, out, err = rec.cmd(pid, 1, ["python3", "-I", str(ROOT / "tools" / "vf_static_tolerance.py"), str(work / "dist")], work)
    rec.check(pid, "project", "vf_static_tolerance", "PASS" if rc == 0 else "FAIL", "static vs VF within tolerance (advance 0, bbox 3, shape 12%)", actual={"exit_code": rc}, message=out.strip()[:1500] or err[-500:])
    print("vf-static-tolerance:", rec.end(pid))
    if args.against_run:
        old = ROOT / "runs" / str(args.against_run) / "work" / "dist"
        pid = rec.begin("shaping-matrix", isha)
        rc, out, err = rec.cmd(pid, 1, ["python3", "-I", str(ROOT / "tools" / "shaping_matrix.py"), str(old), str(work / "dist")], work)
        rec.check(pid, "project", "shaping_matrix", "PASS" if rc == 0 else "FAIL", f"hb-shape output identical to run {args.against_run}",
                  actual={"exit_code": rc, "against_run": args.against_run}, message=out.strip()[-1500:] or err[-500:])
        print("shaping-matrix:", rec.end(pid))

    # 5. FontBakery (unconfigured; statics as one family, VF separately)
    for profile in ("universal", "opentype", "microsoft", "adobefonts"):
        for group, files in (("statics", statics), ("vf", [vf] if vf else [])):
            if not files: continue
            pid = rec.begin(f"fontbakery-{profile}-{group}", isha)
            out_json = work / f"fb-{profile}-{group}.json"
            rc, out, err = rec.cmd(pid, 1, [str(FB), f"check-{profile}", "--skip-network", "-n", "-C", "-F", "--json", str(out_json), *map(str, files)], work, 1800)
            if out_json.exists():
                rec.artifact(pid, "report", out_json, "json")
            record_fontbakery(rec, pid, out_json, arts, rc, group, profile)
            print(f"fontbakery-{profile}-{group}:", rec.end(pid))
    con.execute("UPDATE runs SET state='WAITING_REVIEW',finished_at=? WHERE id=?", (now(), run))
    con.execute("INSERT INTO events(family_id,run_id,actor,actor_type,kind,payload_json) VALUES(?,?,?,?,?,?)", (rev["family_id"], run, "ledger.py", "system", "run.finished", "{}"))
    print(f"run {run} recorded; review with: tools/ledger.py status --run {run}")


# ---------------------------------------------------------------- status and waivers
def fb_version(con, run):
    return one(con, "SELECT tv.version FROM runs r JOIN tool_versions tv ON tv.toolchain_id=r.toolchain_id WHERE r.id=? AND tv.tool='fontbakery'", (run,))


def open_findings(con, run):
    """Every FAIL/ERROR/WARN check of the latest passes with its waiver state."""
    ver = fb_version(con, run); rows = []
    for c in con.execute("""SELECT lc.id,lc.status,lc.message,lc.actual_json,lc.case_key,lc.stage,lc.check_def_id,lc.subject_artifact_id,d.tool,d.check_key,a.filename,a.sha256
                            FROM latest_checks lc JOIN check_defs d ON d.id=lc.check_def_id LEFT JOIN artifacts a ON a.id=lc.subject_artifact_id
                            WHERE lc.run_id=? AND lc.status IN ('FAIL','ERROR','WARN') ORDER BY d.tool,d.check_key,a.filename""", (run,)):
        codes = (json.loads(c["actual_json"]).get("codes") if c["actual_json"] else None) or [""]
        waived = c["sha256"] is not None and all(one(con, "SELECT 1 FROM effective_decisions WHERE kind='WAIVE' AND check_def_id=? AND subject_sha256=? AND tool_version=? AND scope=? AND reason LIKE ? LIMIT 1",
                                                      (c["check_def_id"], c["sha256"], ver, f"waiver:{code}", f"%[msg:{sha((c['message'] or '').encode())}]%")) for code in codes)
        rows.append((c, codes, waived))
    return rows


def cmd_status(args):
    con = connect()
    run = args.run or one(con, "SELECT max(id) FROM runs")
    r = con.execute("SELECT r.*,rev.label,f.slug FROM runs r JOIN revisions rev ON rev.id=r.revision_id JOIN families f ON f.id=r.family_id WHERE r.id=?", (run,)).fetchone()
    print(f"run {run}: {r['slug']} {r['label']}, state {r['state']}, started {r['started_at']}")
    print("passes:", ", ".join(f"{p['stage']}={p['state']}" for p in con.execute("SELECT stage,state FROM latest_passes WHERE run_id=? ORDER BY id", (run,))))
    print("check totals:", {x["status"]: x["n"] for x in con.execute("SELECT status,n FROM run_check_summary WHERE run_id=?", (run,))})
    unwaived_bad = 0
    for c, codes, waived in open_findings(con, run):
        bad = c["status"] in ("FAIL", "ERROR") and not waived
        unwaived_bad += bad
        print(f"  {'WAIVED ' if waived else 'OPEN   '}{c['status']:5} {c['tool']}/{c['check_key']} [{','.join(x for x in codes if x)}] {c['filename'] or ''}  ({c['stage']})")
    print(f"unwaived FAIL/ERROR: {unwaived_bad}")
    sys.exit(1 if unwaived_bad else 0)


def cmd_waive(args):
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("refusing: waivers are human decisions and need an interactive terminal (stdin is not a TTY)")
    con = connect()
    run = args.run
    ver = fb_version(con, run); fam = one(con, "SELECT family_id FROM runs WHERE id=?", (run,))
    tool, _, key = args.check.partition(":")
    targets = [(c, codes) for c, codes, w in open_findings(con, run) if c["tool"] == tool and c["check_key"] == key and args.code in codes and c["sha256"] and not w]
    seen = set(); targets = [t for t in targets if not (t[0]["sha256"] in seen or seen.add(t[0]["sha256"]))]   # one decision per binary
    if not targets:
        sys.exit("no open matching checks")
    print(f"WAIVE {tool}/{key} message code '{args.code}' for fontbakery {ver}\nreason: {args.reason}\nfor these exact binaries:")
    for c, _ in targets:
        print(f"  {c['filename']}  sha256 {c['sha256']}  message sha256 {sha((c['message'] or '').encode())[:16]}")
    if input("type WAIVE to record these decisions as yourself: ").strip() != "WAIVE":
        sys.exit("cancelled")
    who = getpass.getuser()
    for c, _ in targets:
        con.execute("""INSERT INTO decisions(family_id,run_id,kind,actor,actor_type,scope,subject_type,subject_sha256,check_def_id,tool_version,reason)
                       VALUES(?,?,'WAIVE',?, 'human',?,'artifact',?,?,?,?)""",
                    (fam, run, who, f"waiver:{args.code}", c["sha256"], c["check_def_id"], ver, f"{args.reason} [msg:{sha((c['message'] or '').encode())}]"))
    print(f"recorded {len(targets)} waiver decisions by {who}")


def cmd_waive_carry(args):
    """Re-apply earlier human waivers to a new run's binaries when the finding (check, code, message text, tool version) is identical."""
    if not args.dry_run and not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("refusing: waivers are human decisions and need an interactive terminal (stdin is not a TTY)")
    con = connect(); run = args.run; ver = fb_version(con, run); fam = one(con, "SELECT family_id FROM runs WHERE id=?", (run,))
    prior = {}
    for d in con.execute("SELECT * FROM effective_decisions WHERE kind='WAIVE' AND tool_version=? AND actor_type='human'", (ver,)):
        m = re.search(r"\[msg:([0-9a-f]{64})\]", d["reason"])
        if m: prior.setdefault((d["check_def_id"], d["scope"], m.group(1)), d)
    todo, seen = [], set()
    for c, codes, waived in open_findings(con, run):
        if waived or c["sha256"] is None or c["status"] not in ("FAIL", "ERROR", "WARN"): continue
        h = sha((c["message"] or "").encode())
        for code in codes:
            d = prior.get((c["check_def_id"], f"waiver:{code}", h))
            if d and (c["sha256"], c["check_def_id"], d["scope"]) not in seen:
                seen.add((c["sha256"], c["check_def_id"], d["scope"])); todo.append((c, d, h))
    if not todo:
        sys.exit("nothing to carry")
    print(f"Carry {len(todo)} earlier waivers (identical finding text, same tool version {ver}) to run {run}:")
    groups = {}
    for c, d, h in todo: groups.setdefault((c["check_key"], d["scope"], re.sub(r" \[msg:[0-9a-f]+\]", "", d["reason"])), []).append(c["filename"])
    for (key, scope, reason), files in sorted(groups.items()):
        print(f"  {key} [{scope[7:]}] x{len(files)}: {reason}")
    left = [c for c, codes, w in open_findings(con, run) if not w and c["status"] in ("FAIL", "ERROR") and (c["sha256"], c["check_def_id"]) not in {(x[0]["sha256"], x[0]["check_def_id"]) for x in todo}]
    print(f"Open FAIL/ERROR that would remain with no waiver: {len(left)}")
    if args.dry_run:
        print("dry run: nothing recorded"); return
    if input("type WAIVE to record these decisions as yourself: ").strip() != "WAIVE":
        sys.exit("cancelled")
    who = getpass.getuser()
    for c, d, h in todo:
        base = re.sub(r" \[msg:[0-9a-f]+\]", "", d["reason"])
        con.execute("""INSERT INTO decisions(family_id,run_id,kind,actor,actor_type,scope,subject_type,subject_sha256,check_def_id,tool_version,reason,supersedes_id)
                       VALUES(?,?,'WAIVE',?, 'human',?,'artifact',?,?,?,?,NULL)""", (fam, run, who, d["scope"], c["sha256"], c["check_def_id"], ver, f"{base} (carried forward from decision {d['id']}) [msg:{h}]"))
    print(f"recorded {len(todo)} waiver decisions by {who}")


APPROVE_SCOPES = ("design", "license", "historical", "physical_proof")


def cmd_approve(args):
    """Record a human APPROVE bound to one revision's exact source hash. Release approvals are bound to a manifest and are not handled here."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("refusing: approvals are human decisions and need an interactive terminal (stdin is not a TTY)")
    con = connect()
    rev = con.execute("SELECT r.*,f.slug FROM revisions r JOIN families f ON f.id=r.family_id WHERE f.slug=? AND r.label=?", (args.family, args.revision)).fetchone()
    if not rev:
        sys.exit("unknown family/revision")
    print(f"APPROVE scope '{args.scope}' for {rev['slug']} revision {rev['label']} ({rev['kind']})\n  source sha256 {rev['source_sha256']}\n  git commit {rev['git_commit']}\n  reason: {args.reason}")
    print("This approval applies to exactly this source hash; any later revision needs its own.")
    if input("type APPROVE to record this decision as yourself: ").strip() != "APPROVE":
        sys.exit("cancelled")
    who = getpass.getuser()
    did = con.execute("""INSERT INTO decisions(family_id,kind,actor,actor_type,scope,subject_type,subject_sha256,reason)
                         VALUES(?,'APPROVE',?, 'human',?,'revision',?,?)""", (rev["family_id"], who, args.scope, rev["source_sha256"], args.reason)).lastrowid
    print(f"recorded decision {did}: APPROVE {args.scope} for {rev['label']} by {who}")


# ---------------------------------------------------------------- releases
RELEASE_LICENSE_FILES = ("OFL.txt",)


def release_gate(con, run):
    """Return (family_id, revision_row, problems) for a run being considered for release."""
    r = con.execute("SELECT r.*,rev.label,rev.source_sha256 FROM runs r JOIN revisions rev ON rev.id=r.revision_id WHERE r.id=?", (run,)).fetchone()
    if not r:
        sys.exit("unknown run")
    problems = []
    bad = [c for c, codes, w in open_findings(con, run) if c["status"] in ("FAIL", "ERROR") and not w]
    if bad: problems.append(f"{len(bad)} unwaived FAIL/ERROR in run {run}")
    if any(p["state"] in ("FAIL", "ERROR", "INTERRUPTED", "RUNNING") and p["stage"] in ("build", "binaries", "legacy-tests", "ots", "vf-static-tolerance", "shaping-matrix") for p in con.execute("SELECT stage,state FROM latest_passes WHERE run_id=?", (run,))):
        problems.append("a non-FontBakery stage did not pass")
    if not con.execute("SELECT 1 FROM effective_decisions WHERE kind='APPROVE' AND actor_type='human' AND scope='license' AND subject_type='revision' AND subject_sha256=? AND family_id=?", (r["source_sha256"], r["family_id"])).fetchone():
        problems.append(f"no human license APPROVE bound to revision {r['label']} (source {r['source_sha256'][:12]})")
    return r, problems


def cmd_release_manifest(args):
    """Build and store the release manifest for a run (no authority: approval is a separate human step)."""
    con = connect(); r, problems = release_gate(con, args.run)
    from fontTools.ttLib import TTFont
    import io
    files = []
    for a in con.execute("SELECT a.filename,a.sha256,a.format FROM artifacts a JOIN passes p ON p.id=a.pass_id WHERE p.run_id=? AND a.role='font' ORDER BY a.filename", (args.run,)):
        data = one(con, "SELECT data FROM blobs WHERE sha256=?", (a["sha256"],))
        if a["format"] != "ttc":
            t = TTFont(io.BytesIO(data))
            if t["name"].getDebugName(5) != f"Version {args.version}" or abs(float(t["head"].fontRevision) - float(args.version)) > 0.0001:
                problems.append(f"{a['filename']}: version fields do not match {args.version}")
        files.append({"path": a["filename"], "role": "font", "sha256": a["sha256"]})
    for name in RELEASE_LICENSE_FILES:
        h = one(con, "SELECT sha256 FROM revision_files WHERE revision_id=? AND path=?", (r["revision_id"], name))
        if not h: problems.append(f"{name} missing from the revision")
        else: files.append({"path": name, "role": "license", "sha256": h})
    if problems:
        print("NOT READY:"); [print("  -", x) for x in problems]; sys.exit(1)
    snap = one(con, "SELECT snapshot_json FROM toolchains WHERE id=?", (r["toolchain_id"],))
    manifest = {"family": one(con, "SELECT slug FROM families WHERE id=?", (r["family_id"],)), "version": args.version, "revision": r["label"], "source_sha256": r["source_sha256"],
                "run_id": args.run, "toolchain": json.loads(snap), "files": sorted(files, key=lambda f: f["path"])}
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    h = blob(con, raw, "application/json")
    print(raw.decode()); print(f"manifest sha256 {h}\nstored as a blob; nothing is released or approved yet.")


def cmd_approve_release(args):
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("refusing: approvals are human decisions and need an interactive terminal (stdin is not a TTY)")
    con = connect(); raw = one(con, "SELECT data FROM blobs WHERE sha256=?", (args.manifest,))
    if raw is None: sys.exit("no such manifest blob")
    m = json.loads(raw); fam = one(con, "SELECT id FROM families WHERE slug=?", (m["family"],))
    print(f"APPROVE RELEASE {m['family']} {m['version']} (revision {m['revision']}, run {m['run_id']})\nmanifest sha256 {args.manifest}")
    for f in m["files"]: print(f"  {f['role']:8} {f['path']}  {f['sha256'][:16]}...")
    print("This approves exactly these files. Nothing is published by this command.")
    if input("type APPROVE RELEASE to record this decision as yourself: ").strip() != "APPROVE RELEASE":
        sys.exit("cancelled")
    who = getpass.getuser()
    did = con.execute("""INSERT INTO decisions(family_id,kind,actor,actor_type,scope,subject_type,subject_sha256,reason)
                         VALUES(?,'APPROVE',?, 'human','release','release_manifest',?,?)""", (fam, who, args.manifest, args.reason)).lastrowid
    print(f"recorded decision {did}: APPROVE release by {who}")


def cmd_release(args):
    """Record the release (the database trigger refuses it without a matching human approval) and export files locally."""
    con = connect(); raw = one(con, "SELECT data FROM blobs WHERE sha256=?", (args.manifest,))
    if raw is None: sys.exit("no such manifest blob")
    m = json.loads(raw); fam = one(con, "SELECT id FROM families WHERE slug=?", (m["family"],))
    d = con.execute("SELECT id FROM effective_decisions WHERE kind='APPROVE' AND actor_type='human' AND scope='release' AND subject_type='release_manifest' AND subject_sha256=? AND family_id=? ORDER BY id DESC", (args.manifest, fam)).fetchone()
    if not d: sys.exit("no effective human release APPROVE for this manifest hash; run approve-release in a terminal")
    r, problems = release_gate(con, m["run_id"])
    if problems: sys.exit("run no longer qualifies: " + "; ".join(problems))
    con.execute("BEGIN")
    try:
        rid = con.execute("INSERT INTO releases(family_id,run_id,version,manifest_sha256,approved_decision_id) VALUES(?,?,?,?,?)", (fam, m["run_id"], m["version"], args.manifest, d["id"])).lastrowid
        for f in m["files"]: con.execute("INSERT INTO release_files VALUES(?,?,?,?)", (rid, f["path"], f["role"], f["sha256"]))
        con.execute("UPDATE runs SET state='RELEASED' WHERE id=?", (m["run_id"],))
        con.execute("INSERT INTO events(family_id,run_id,actor,actor_type,kind,payload_json) VALUES(?,?,?,?,?,?)", (fam, m["run_id"], "ledger.py", "system", "release.recorded", json.dumps({"release_id": rid, "version": m["version"], "manifest_sha256": args.manifest})))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK"); raise
    out = ROOT / "dist" / f"{m['family']}-{m['version']}"; out.mkdir(parents=True, exist_ok=True)
    lines = []
    for f in m["files"]:
        data = one(con, "SELECT data FROM blobs WHERE sha256=?", (f["sha256"],))
        assert sha(data) == f["sha256"]
        (out / f["path"]).write_bytes(data); lines.append(f"{f['sha256']}  {f['path']}\n")
    (out / "SHA256SUMS").write_text("".join(lines)); (out / "manifest.json").write_bytes(raw)
    print(f"release {rid} recorded ({m['version']}, approval decision {d['id']}); files exported and hash-verified in {out}\nNothing has been published.")


def main():
    ap = argparse.ArgumentParser(description=__doc__); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    p = sub.add_parser("import"); p.add_argument("--family", required=True); p.add_argument("--family-name"); p.add_argument("--label", required=True)
    p.add_argument("--kind", required=True, choices=["BASELINE", "CANDIDATE", "WORKING", "RELEASE"]); p.add_argument("--parent"); p.add_argument("--path", required=True); p.add_argument("--note")
    p.set_defaults(fn=cmd_import)
    p = sub.add_parser("run"); p.add_argument("--family", required=True); p.add_argument("--revision", required=True); p.add_argument("--intent", required=True)
    p.add_argument("--against-run", type=int, help="earlier run whose binaries the shaping matrix compares against"); p.set_defaults(fn=cmd_run)
    p = sub.add_parser("status"); p.add_argument("--run", type=int); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("waive"); p.add_argument("--run", type=int, required=True); p.add_argument("--check", required=True, help="tool:check_key, e.g. fontbakery:opentype/code_pages")
    p.add_argument("--code", required=True, help="FontBakery message code"); p.add_argument("--reason", required=True); p.set_defaults(fn=cmd_waive)
    p = sub.add_parser("approve"); p.add_argument("--family", required=True); p.add_argument("--revision", required=True)
    p.add_argument("--scope", required=True, choices=APPROVE_SCOPES); p.add_argument("--reason", required=True); p.set_defaults(fn=cmd_approve)
    p = sub.add_parser("release-manifest"); p.add_argument("--run", type=int, required=True); p.add_argument("--version", required=True); p.set_defaults(fn=cmd_release_manifest)
    p = sub.add_parser("approve-release"); p.add_argument("--manifest", required=True); p.add_argument("--reason", required=True); p.set_defaults(fn=cmd_approve_release)
    p = sub.add_parser("release"); p.add_argument("--manifest", required=True); p.set_defaults(fn=cmd_release)
    p = sub.add_parser("waive-carry"); p.add_argument("--run", type=int, required=True); p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_waive_carry)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()

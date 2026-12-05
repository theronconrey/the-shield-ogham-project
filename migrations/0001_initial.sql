-- Shield Ogham evidence database, migration 1 (replaces the intake starter schema).
-- Per connection: PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000; journal_mode=WAL is persistent.
-- Single writer. All timestamps are ISO-8601 UTC. Evidence tables are append-only (triggers below).
--
-- Model, outermost to innermost:
--   family (a font) -> revision (immutable source snapshot) -> run (one pipeline execution, with a
--   policy and a toolchain) -> pass (a stage attempt) -> command / artifact / check -> measurement.
-- A check result names the exact font binary (artifact -> blob sha256) it tested, and every check
-- belongs to a catalog entry (check_defs), so the same check and case can be compared across
-- revisions and families with plain SQL (see view check_history).

PRAGMA foreign_keys=ON;
PRAGMA journal_mode=WAL;
PRAGMA busy_timeout=5000;
BEGIN;

CREATE TABLE schema_migrations(
  version INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));

-- ---------- content-addressed storage ----------
CREATE TABLE blobs(
  sha256 TEXT PRIMARY KEY CHECK(length(sha256)=64),
  media_type TEXT NOT NULL,
  byte_count INTEGER NOT NULL CHECK(byte_count=length(data)),
  data BLOB NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));

-- ---------- what is being built ----------
CREATE TABLE families(
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  description TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));

CREATE TABLE faces(                             -- the variants a family ships: Regular, Bold, VF, TTC, ...
  id INTEGER PRIMARY KEY,
  family_id INTEGER NOT NULL REFERENCES families(id),
  slug TEXT NOT NULL,
  name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('static','variable','collection')),
  UNIQUE(family_id,slug),
  UNIQUE(id,family_id));

CREATE TABLE revisions(
  id INTEGER PRIMARY KEY,
  family_id INTEGER NOT NULL REFERENCES families(id),
  label TEXT NOT NULL,
  parent_id INTEGER,
  kind TEXT NOT NULL CHECK(kind IN ('BASELINE','CANDIDATE','WORKING','RELEASE')),
  git_commit TEXT,
  source_sha256 TEXT NOT NULL CHECK(length(source_sha256)=64),   -- hash of the sorted file manifest
  contract_json TEXT CHECK(contract_json IS NULL OR json_valid(contract_json)),
  note TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE(family_id,label),
  UNIQUE(id,family_id),
  FOREIGN KEY(parent_id,family_id) REFERENCES revisions(id,family_id));   -- parent is in the same family

CREATE TABLE revision_files(
  revision_id INTEGER NOT NULL REFERENCES revisions(id),
  path TEXT NOT NULL,
  sha256 TEXT NOT NULL REFERENCES blobs(sha256),
  PRIMARY KEY(revision_id,path));

-- ---------- how it is checked ----------
CREATE TABLE policies(
  id INTEGER PRIMARY KEY,
  label TEXT NOT NULL,
  sha256 TEXT NOT NULL UNIQUE REFERENCES blobs(sha256),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));

CREATE TABLE toolchains(                       -- deduplicated environment snapshot
  id INTEGER PRIMARY KEY,
  sha256 TEXT NOT NULL UNIQUE CHECK(length(sha256)=64),
  snapshot_json TEXT NOT NULL CHECK(json_valid(snapshot_json)),  -- OS, locale, git dirty state, ...
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));

CREATE TABLE tool_versions(
  toolchain_id INTEGER NOT NULL REFERENCES toolchains(id),
  tool TEXT NOT NULL,
  version TEXT NOT NULL,
  path TEXT,
  origin TEXT NOT NULL CHECK(origin IN ('rpm','pip','venv','other')),
  PRIMARY KEY(toolchain_id,tool));

CREATE TABLE check_defs(                       -- stable catalog so results compare across revisions
  id INTEGER PRIMARY KEY,
  tool TEXT NOT NULL,                          -- 'project', 'fontbakery', 'ots', 'fonttools', ...
  check_key TEXT NOT NULL,
  title TEXT,
  UNIQUE(tool,check_key));

-- ---------- executions ----------
CREATE TABLE runs(
  id INTEGER PRIMARY KEY,
  family_id INTEGER NOT NULL REFERENCES families(id),
  revision_id INTEGER NOT NULL,
  parent_run_id INTEGER REFERENCES runs(id),
  policy_id INTEGER REFERENCES policies(id),
  toolchain_id INTEGER REFERENCES toolchains(id),
  intent TEXT NOT NULL,
  scope TEXT NOT NULL DEFAULT 'partial' CHECK(scope IN ('partial','release')),
  offline INTEGER NOT NULL DEFAULT 1 CHECK(offline IN (0,1)),
  state TEXT NOT NULL CHECK(state IN ('QUEUED','RUNNING','WAITING_REVIEW','BLOCKED','FAILED','PASSED','RELEASED','CANCELLED','INTERRUPTED')),
  started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  finished_at TEXT,
  UNIQUE(id,family_id),
  FOREIGN KEY(revision_id,family_id) REFERENCES revisions(id,family_id));

CREATE TABLE passes(
  id INTEGER PRIMARY KEY,
  run_id INTEGER NOT NULL REFERENCES runs(id),
  stage TEXT NOT NULL,
  attempt INTEGER NOT NULL CHECK(attempt>0),
  state TEXT NOT NULL CHECK(state IN ('QUEUED','RUNNING','PASS','FAIL','WARN','SKIP','BLOCKED','ERROR','CANCELLED','INTERRUPTED')),
  input_sha256 TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  summary TEXT,
  UNIQUE(run_id,stage,attempt));

CREATE TABLE pass_inputs(                      -- what a pass consumed, for invalidation
  pass_id INTEGER NOT NULL REFERENCES passes(id),
  role TEXT NOT NULL,
  sha256 TEXT NOT NULL REFERENCES blobs(sha256),
  PRIMARY KEY(pass_id,role,sha256));

CREATE TABLE commands(
  id INTEGER PRIMARY KEY,
  pass_id INTEGER NOT NULL REFERENCES passes(id),
  seq INTEGER NOT NULL,
  argv_json TEXT NOT NULL CHECK(json_valid(argv_json)),
  cwd TEXT NOT NULL,
  env_json TEXT CHECK(env_json IS NULL OR json_valid(env_json)),  -- sanitized
  started_at TEXT NOT NULL,
  finished_at TEXT,
  exit_code INTEGER,
  timeout_seconds INTEGER,
  timed_out INTEGER NOT NULL DEFAULT 0 CHECK(timed_out IN (0,1)),
  UNIQUE(pass_id,seq));

CREATE TABLE command_output(
  command_id INTEGER NOT NULL REFERENCES commands(id),
  seq INTEGER NOT NULL,
  stream TEXT NOT NULL CHECK(stream IN ('stdout','stderr')),
  data BLOB NOT NULL,
  captured_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  PRIMARY KEY(command_id,seq));

CREATE TABLE artifacts(
  id INTEGER PRIMARY KEY,
  pass_id INTEGER NOT NULL REFERENCES passes(id),
  role TEXT NOT NULL,                           -- 'font','report','proof','log',...
  filename TEXT NOT NULL,
  sha256 TEXT NOT NULL REFERENCES blobs(sha256),
  format TEXT,                                  -- 'static-ttf','vf-ttf','ttc','json','png',...
  style TEXT,                                   -- free-text label as the tool reported it
  face_id INTEGER REFERENCES faces(id),         -- which variant this is, when role='font'
  UNIQUE(pass_id,role,filename));
CREATE INDEX artifacts_sha ON artifacts(sha256);

-- ---------- results ----------
CREATE TABLE checks(
  id INTEGER PRIMARY KEY,
  pass_id INTEGER NOT NULL REFERENCES passes(id),
  check_def_id INTEGER NOT NULL REFERENCES check_defs(id),
  subject_artifact_id INTEGER REFERENCES artifacts(id),   -- the exact binary tested
  case_key TEXT NOT NULL DEFAULT '',                        -- canonical, e.g. 'pair=TH;style=Bold;orn=1'
  case_json TEXT CHECK(case_json IS NULL OR json_valid(case_json)),
  status TEXT NOT NULL CHECK(status IN ('PASS','FAIL','WARN','SKIP','ERROR','INFO')),
  severity TEXT CHECK(severity IS NULL OR severity IN ('BLOCKER','MAJOR','MINOR','INFO')),
  expected_json TEXT CHECK(expected_json IS NULL OR json_valid(expected_json)),
  actual_json TEXT CHECK(actual_json IS NULL OR json_valid(actual_json)),
  message TEXT,
  evidence_artifact_id INTEGER REFERENCES artifacts(id),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
CREATE UNIQUE INDEX checks_identity ON checks(pass_id,check_def_id,case_key,ifnull(subject_artifact_id,0));
CREATE INDEX checks_def_case ON checks(check_def_id,case_key);
CREATE INDEX checks_status ON checks(pass_id,status);

CREATE TABLE measurements(                      -- numeric values kept queryable for trends and diffs
  check_id INTEGER NOT NULL REFERENCES checks(id),
  name TEXT NOT NULL,
  value REAL NOT NULL,
  unit TEXT,
  PRIMARY KEY(check_id,name));
CREATE INDEX measurements_name ON measurements(name);

CREATE TABLE findings(                          -- a problem, tracked across runs by fingerprint
  id INTEGER PRIMARY KEY,
  family_id INTEGER NOT NULL REFERENCES families(id),
  fingerprint TEXT NOT NULL,
  severity TEXT NOT NULL CHECK(severity IN ('BLOCKER','MAJOR','MINOR','INFO')),
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  proposed_fix TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE(family_id,fingerprint));

CREATE TABLE finding_checks(
  finding_id INTEGER NOT NULL REFERENCES findings(id),
  check_id INTEGER NOT NULL REFERENCES checks(id),
  PRIMARY KEY(finding_id,check_id));

-- ---------- decisions (append-only; a new row supersedes an old one) ----------
CREATE TABLE decisions(
  id INTEGER PRIMARY KEY,
  family_id INTEGER NOT NULL REFERENCES families(id),
  run_id INTEGER REFERENCES runs(id),
  finding_id INTEGER REFERENCES findings(id),
  kind TEXT NOT NULL CHECK(kind IN ('APPROVE','REJECT','WAIVE','DEFER','CHANGE_REQUEST','REVOKE')),
  actor TEXT NOT NULL,
  actor_type TEXT NOT NULL CHECK(actor_type IN ('human','agent','system')),
  scope TEXT NOT NULL,                          -- 'design','historical','license','waiver','physical_proof','release',...
  subject_type TEXT NOT NULL CHECK(subject_type IN ('revision','artifact','release_manifest','check')),
  subject_sha256 TEXT NOT NULL,                 -- the exact bytes or manifest this applies to
  check_def_id INTEGER REFERENCES check_defs(id),   -- waivers bind to a check ...
  tool_version TEXT,                                -- ... a tool version ...
  reason TEXT NOT NULL,
  expires_at TEXT,
  supersedes_id INTEGER REFERENCES decisions(id),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CHECK(NOT (kind IN ('APPROVE','WAIVE') AND actor_type<>'human')));   -- approval is never simulated

-- ---------- historical evidence ----------
CREATE TABLE sources(
  id INTEGER PRIMARY KEY,
  url TEXT NOT NULL,
  title TEXT NOT NULL,
  locator TEXT,
  retrieved_at TEXT NOT NULL,
  sha256 TEXT REFERENCES blobs(sha256),
  rights_note TEXT,
  UNIQUE(url,retrieved_at));

CREATE TABLE historical_reviews(
  id INTEGER PRIMARY KEY,
  family_id INTEGER NOT NULL REFERENCES families(id),
  revision_id INTEGER NOT NULL REFERENCES revisions(id),
  source_id INTEGER NOT NULL REFERENCES sources(id),
  glyph TEXT NOT NULL,
  reviewer TEXT NOT NULL,
  reviewer_kind TEXT NOT NULL CHECK(reviewer_kind IN ('human','model')),
  model_version TEXT,
  independence_group TEXT NOT NULL,             -- reviewers sharing a group are not independent
  observed_json TEXT NOT NULL CHECK(json_valid(observed_json)),
  verdict TEXT NOT NULL CHECK(verdict IN ('MATCH','ADAPTATION','MISMATCH','UNCERTAIN')),
  confidence TEXT CHECK(confidence IS NULL OR confidence IN ('LOW','MEDIUM','HIGH')),
  evidence_artifact_id INTEGER REFERENCES artifacts(id),
  note TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));

-- ---------- audit trail and releases ----------
CREATE TABLE events(
  id INTEGER PRIMARY KEY,
  family_id INTEGER REFERENCES families(id),
  run_id INTEGER REFERENCES runs(id),
  actor TEXT NOT NULL,
  actor_type TEXT NOT NULL CHECK(actor_type IN ('human','agent','system')),
  kind TEXT NOT NULL,
  payload_json TEXT NOT NULL CHECK(json_valid(payload_json)),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
CREATE INDEX events_run ON events(run_id,id);

CREATE TABLE releases(
  id INTEGER PRIMARY KEY,
  family_id INTEGER NOT NULL REFERENCES families(id),
  run_id INTEGER NOT NULL UNIQUE,
  version TEXT NOT NULL,
  manifest_sha256 TEXT NOT NULL REFERENCES blobs(sha256),
  approved_decision_id INTEGER NOT NULL REFERENCES decisions(id),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE(family_id,version),
  FOREIGN KEY(run_id,family_id) REFERENCES runs(id,family_id));

CREATE TABLE release_files(
  release_id INTEGER NOT NULL REFERENCES releases(id),
  path TEXT NOT NULL,
  role TEXT NOT NULL,
  sha256 TEXT NOT NULL REFERENCES blobs(sha256),
  PRIMARY KEY(release_id,path));

-- ---------- invariants the database can enforce itself ----------
CREATE TRIGGER releases_require_human_approval BEFORE INSERT ON releases
WHEN NOT EXISTS(SELECT 1 FROM decisions d WHERE d.id=NEW.approved_decision_id AND d.kind='APPROVE'
  AND d.actor_type='human' AND d.scope='release' AND d.subject_type='release_manifest'
  AND d.subject_sha256=NEW.manifest_sha256 AND d.family_id=NEW.family_id)
BEGIN SELECT RAISE(ABORT,'release needs a human APPROVE decision bound to this manifest hash'); END;

CREATE TRIGGER checks_subject_same_family BEFORE INSERT ON checks
WHEN NEW.subject_artifact_id IS NOT NULL AND (
  (SELECT r.family_id FROM artifacts a JOIN passes p ON p.id=a.pass_id JOIN runs r ON r.id=p.run_id WHERE a.id=NEW.subject_artifact_id)
  IS NOT (SELECT r.family_id FROM passes p JOIN runs r ON r.id=p.run_id WHERE p.id=NEW.pass_id))
BEGIN SELECT RAISE(ABORT,'check subject artifact belongs to a different family'); END;

CREATE TRIGGER artifacts_face_same_family BEFORE INSERT ON artifacts
WHEN NEW.face_id IS NOT NULL AND (SELECT family_id FROM faces WHERE id=NEW.face_id)
  IS NOT (SELECT r.family_id FROM passes p JOIN runs r ON r.id=p.run_id WHERE p.id=NEW.pass_id)
BEGIN SELECT RAISE(ABORT,'artifact face belongs to a different family'); END;

-- evidence is append-only: no UPDATE or DELETE
CREATE TRIGGER blobs_ro_u BEFORE UPDATE ON blobs BEGIN SELECT RAISE(ABORT,'blobs are immutable'); END;
CREATE TRIGGER blobs_ro_d BEFORE DELETE ON blobs BEGIN SELECT RAISE(ABORT,'blobs are immutable'); END;
CREATE TRIGGER revisions_ro_u BEFORE UPDATE ON revisions BEGIN SELECT RAISE(ABORT,'revisions are immutable'); END;
CREATE TRIGGER revisions_ro_d BEFORE DELETE ON revisions BEGIN SELECT RAISE(ABORT,'revisions are immutable'); END;
CREATE TRIGGER revision_files_ro_u BEFORE UPDATE ON revision_files BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER revision_files_ro_d BEFORE DELETE ON revision_files BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER artifacts_ro_u BEFORE UPDATE ON artifacts BEGIN SELECT RAISE(ABORT,'artifacts are immutable'); END;
CREATE TRIGGER artifacts_ro_d BEFORE DELETE ON artifacts BEGIN SELECT RAISE(ABORT,'artifacts are immutable'); END;
CREATE TRIGGER checks_ro_u BEFORE UPDATE ON checks BEGIN SELECT RAISE(ABORT,'check results are immutable'); END;
CREATE TRIGGER checks_ro_d BEFORE DELETE ON checks BEGIN SELECT RAISE(ABORT,'check results are immutable'); END;
CREATE TRIGGER measurements_ro_u BEFORE UPDATE ON measurements BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER measurements_ro_d BEFORE DELETE ON measurements BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER command_output_ro_u BEFORE UPDATE ON command_output BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER command_output_ro_d BEFORE DELETE ON command_output BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER decisions_ro_u BEFORE UPDATE ON decisions BEGIN SELECT RAISE(ABORT,'decisions are append-only; supersede instead'); END;
CREATE TRIGGER decisions_ro_d BEFORE DELETE ON decisions BEGIN SELECT RAISE(ABORT,'decisions are append-only'); END;
CREATE TRIGGER events_ro_u BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
CREATE TRIGGER events_ro_d BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
CREATE TRIGGER releases_ro_u BEFORE UPDATE ON releases BEGIN SELECT RAISE(ABORT,'releases are immutable'); END;
CREATE TRIGGER releases_ro_d BEFORE DELETE ON releases BEGIN SELECT RAISE(ABORT,'releases are immutable'); END;

-- ---------- views ----------
CREATE VIEW latest_passes AS
  SELECT p.* FROM passes p
  WHERE NOT EXISTS(SELECT 1 FROM passes q WHERE q.run_id=p.run_id AND q.stage=p.stage AND q.attempt>p.attempt);

CREATE VIEW latest_checks AS
  SELECT c.*, p.run_id, p.stage, p.attempt, r.revision_id, r.family_id
  FROM checks c JOIN latest_passes p ON p.id=c.pass_id JOIN runs r ON r.id=p.run_id;

CREATE VIEW run_check_summary AS
  SELECT run_id, status, count(*) AS n FROM latest_checks GROUP BY run_id, status;

-- the cross-revision view: one row per (family, revision, run, check, case, tested binary)
CREATE VIEW check_history AS
  SELECT f.slug AS family, rev.label AS revision, r.id AS run_id, lc.stage,
         d.tool, d.check_key, lc.case_key, lc.status, lc.severity, lc.message,
         a.format, a.style, fc.slug AS face, a.sha256 AS subject_sha256, lc.id AS check_id
  FROM latest_checks lc
  JOIN runs r ON r.id=lc.run_id
  JOIN families f ON f.id=r.family_id
  JOIN revisions rev ON rev.id=r.revision_id
  JOIN check_defs d ON d.id=lc.check_def_id
  LEFT JOIN artifacts a ON a.id=lc.subject_artifact_id
  LEFT JOIN faces fc ON fc.id=a.face_id;

-- decisions still in force: not superseded or revoked, not expired
CREATE VIEW effective_decisions AS
  SELECT d.* FROM decisions d
  WHERE d.kind<>'REVOKE'
    AND NOT EXISTS(SELECT 1 FROM decisions s WHERE s.supersedes_id=d.id)
    AND (d.expires_at IS NULL OR d.expires_at>strftime('%Y-%m-%dT%H:%M:%fZ','now'));

INSERT INTO schema_migrations(version,name,sha256) VALUES(1,'initial','<filled by migration runner>');
COMMIT;

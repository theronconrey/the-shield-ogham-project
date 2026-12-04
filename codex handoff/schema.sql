-- Shield Ogham Project: proposed initial SQLite migration.
-- Set foreign_keys and busy_timeout on EVERY connection. Use a single writer.
PRAGMA foreign_keys=ON;
PRAGMA journal_mode=WAL;
PRAGMA busy_timeout=5000;
BEGIN;
CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE projects(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, root TEXT NOT NULL);
CREATE TABLE revisions(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id), label TEXT NOT NULL, parent_id INTEGER REFERENCES revisions(id), git_commit TEXT NOT NULL, source_sha256 TEXT NOT NULL, config_json TEXT NOT NULL CHECK(json_valid(config_json)), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(project_id,label));
CREATE TABLE runs(id INTEGER PRIMARY KEY, revision_id INTEGER NOT NULL REFERENCES revisions(id), parent_run_id INTEGER REFERENCES runs(id), state TEXT NOT NULL CHECK(state IN ('QUEUED','RUNNING','WAITING_REVIEW','BLOCKED','FAILED','CANCELLED','PASSED','RELEASED','INTERRUPTED')), policy_sha256 TEXT NOT NULL, environment_json TEXT NOT NULL CHECK(json_valid(environment_json)), started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, finished_at TEXT);
CREATE TABLE passes(id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id), stage TEXT NOT NULL, attempt INTEGER NOT NULL CHECK(attempt>0), state TEXT NOT NULL CHECK(state IN ('QUEUED','RUNNING','PASS','FAIL','WARN','SKIP','BLOCKED','ERROR','CANCELLED','INTERRUPTED')), input_sha256 TEXT NOT NULL, started_at TEXT, finished_at TEXT, summary TEXT, UNIQUE(run_id,stage,attempt));
CREATE TABLE commands(id INTEGER PRIMARY KEY, pass_id INTEGER NOT NULL REFERENCES passes(id), argv_json TEXT NOT NULL CHECK(json_valid(argv_json)), cwd TEXT NOT NULL, tool_version TEXT, started_at TEXT NOT NULL, finished_at TEXT, exit_code INTEGER, timeout INTEGER NOT NULL DEFAULT 0 CHECK(timeout IN (0,1)));
CREATE TABLE command_output(command_id INTEGER NOT NULL REFERENCES commands(id), seq INTEGER NOT NULL, stream TEXT NOT NULL CHECK(stream IN ('stdout','stderr')), data BLOB NOT NULL, captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(command_id,seq));
CREATE TABLE blobs(sha256 TEXT PRIMARY KEY CHECK(length(sha256)=64), media_type TEXT NOT NULL, data BLOB NOT NULL, byte_count INTEGER NOT NULL CHECK(byte_count=length(data)), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE artifacts(id INTEGER PRIMARY KEY, pass_id INTEGER NOT NULL REFERENCES passes(id), role TEXT NOT NULL, filename TEXT NOT NULL, sha256 TEXT NOT NULL REFERENCES blobs(sha256), UNIQUE(pass_id,role,filename));
CREATE TABLE checks(id INTEGER PRIMARY KEY, pass_id INTEGER NOT NULL REFERENCES passes(id), artifact_id INTEGER REFERENCES artifacts(id), check_key TEXT NOT NULL, case_key TEXT NOT NULL DEFAULT '', status TEXT NOT NULL CHECK(status IN ('PASS','FAIL','WARN','SKIP','ERROR','INFO')), expected_json TEXT CHECK(expected_json IS NULL OR json_valid(expected_json)), actual_json TEXT CHECK(actual_json IS NULL OR json_valid(actual_json)), message TEXT, evidence_artifact_id INTEGER REFERENCES artifacts(id), UNIQUE(pass_id,check_key,case_key));
CREATE TABLE findings(id INTEGER PRIMARY KEY, check_id INTEGER NOT NULL REFERENCES checks(id), severity TEXT NOT NULL CHECK(severity IN ('BLOCKER','MAJOR','MINOR','INFO')), fingerprint TEXT NOT NULL, description TEXT NOT NULL, proposed_fix TEXT);
CREATE TABLE decisions(id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id), finding_id INTEGER REFERENCES findings(id), kind TEXT NOT NULL CHECK(kind IN ('APPROVE','REJECT','WAIVE','DEFER','CHANGE_REQUEST','REVOKE')), actor TEXT NOT NULL, scope TEXT NOT NULL, subject_sha256 TEXT NOT NULL, reason TEXT NOT NULL, expires_at TEXT, supersedes_id INTEGER REFERENCES decisions(id), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE sources(id INTEGER PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL, locator TEXT, retrieved_at TEXT NOT NULL, sha256 TEXT REFERENCES blobs(sha256), rights_note TEXT, UNIQUE(url,retrieved_at));
CREATE TABLE historical_reviews(id INTEGER PRIMARY KEY, pass_id INTEGER NOT NULL REFERENCES passes(id), source_id INTEGER NOT NULL REFERENCES sources(id), glyph TEXT NOT NULL, reviewer TEXT NOT NULL, observed_json TEXT NOT NULL CHECK(json_valid(observed_json)), verdict TEXT NOT NULL CHECK(verdict IN ('MATCH','ADAPTATION','MISMATCH','UNCERTAIN')), evidence_artifact_id INTEGER REFERENCES artifacts(id), note TEXT NOT NULL);
CREATE TABLE events(id INTEGER PRIMARY KEY, run_id INTEGER REFERENCES runs(id), actor TEXT NOT NULL, kind TEXT NOT NULL, payload_json TEXT NOT NULL CHECK(json_valid(payload_json)), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE releases(id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL UNIQUE REFERENCES runs(id), version TEXT NOT NULL UNIQUE, manifest_sha256 TEXT NOT NULL REFERENCES blobs(sha256), approved_decision_id INTEGER NOT NULL REFERENCES decisions(id), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX checks_status ON checks(pass_id,status);
CREATE INDEX passes_run ON passes(run_id,stage,attempt);
CREATE INDEX events_run ON events(run_id,id);
CREATE VIEW latest_passes AS SELECT p.* FROM passes p WHERE NOT EXISTS(SELECT 1 FROM passes q WHERE q.run_id=p.run_id AND q.stage=p.stage AND q.attempt>p.attempt);
CREATE VIEW run_check_summary AS SELECT p.run_id,c.status,count(*) AS n FROM latest_passes p JOIN checks c ON c.pass_id=p.id GROUP BY p.run_id,c.status;
INSERT INTO schema_migrations(version) VALUES(1);
COMMIT;

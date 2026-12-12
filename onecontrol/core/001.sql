BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS identities(
  name TEXT PRIMARY KEY, digest TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS devices(
  id TEXT PRIMARY KEY, state TEXT NOT NULL, online INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS grants(
  agent TEXT REFERENCES identities(name), device TEXT REFERENCES devices(id),
  capability TEXT, action TEXT, PRIMARY KEY(agent,device,capability,action)
);
CREATE TABLE IF NOT EXISTS approvals(
  agent TEXT, fingerprint TEXT, PRIMARY KEY(agent,fingerprint)
);
CREATE TABLE IF NOT EXISTS receipts(
  actor TEXT, command TEXT, fingerprint TEXT, code INTEGER, result TEXT,
  PRIMARY KEY(actor,command)
);
CREATE TABLE IF NOT EXISTS events(
  seq INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
  actor TEXT, operation TEXT, device TEXT, outcome TEXT
);
PRAGMA user_version=1;
COMMIT;

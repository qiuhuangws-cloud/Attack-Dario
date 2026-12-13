CREATE TABLE IF NOT EXISTS pasture_online (
  player TEXT PRIMARY KEY,
  seen INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS pasture_seen ON pasture_online(seen);

CREATE TABLE IF NOT EXISTS pasture_batches (
  player TEXT NOT NULL,
  token TEXT NOT NULL,
  received INTEGER NOT NULL,
  hits INTEGER NOT NULL,
  PRIMARY KEY (player, token)
);
CREATE INDEX IF NOT EXISTS pasture_recent ON pasture_batches(player, received);
CREATE INDEX IF NOT EXISTS pasture_expiry ON pasture_batches(received);

CREATE TABLE IF NOT EXISTS pasture_scores (
  day INTEGER NOT NULL,
  player TEXT NOT NULL,
  team TEXT NOT NULL,
  region TEXT NOT NULL,
  hits INTEGER NOT NULL,
  PRIMARY KEY (day, player, team, region)
);
CREATE TABLE IF NOT EXISTS pasture_total (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  hits INTEGER NOT NULL
);
INSERT OR IGNORE INTO pasture_total (id, hits) VALUES (1, 0);

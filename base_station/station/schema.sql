CREATE TABLE IF NOT EXISTS packets (
    node        TEXT NOT NULL,
    id          INTEGER NOT NULL,
    kind        TEXT NOT NULL,
    source      TEXT NOT NULL,
    received_at REAL NOT NULL,
    sent_at     REAL,
    snr         REAL,
    rssi        INTEGER,
    hops        INTEGER,
    event       TEXT NOT NULL,
    UNIQUE (node, id)
);

CREATE TABLE IF NOT EXISTS nodes (
    node        TEXT PRIMARY KEY,
    long_name   TEXT,
    short_name  TEXT,
    lat         REAL,
    lon         REAL,
    temp_c      REAL,
    humidity    REAL,
    voltage     REAL,
    battery     REAL,
    snr         REAL,
    rssi        INTEGER,
    hops        INTEGER,
    last_heard  REAL NOT NULL,
    last_position_at REAL,
    source      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alarms (
    id          INTEGER PRIMARY KEY,
    node        TEXT NOT NULL,
    kind        TEXT NOT NULL, -- sos / heat / lost
    raised_at   REAL NOT NULL,
    acked_at    REAL,
    cleared_at  REAL
);

CREATE TABLE IF NOT EXISTS retreats (
    sent_at     REAL NOT NULL,
    text        TEXT NOT NULL,
    ok          INTEGER NOT NULL,
    error       TEXT 
);
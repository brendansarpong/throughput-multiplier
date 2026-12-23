import sqlite3
from datetime import datetime, timezone

SCHEMA = """
create table if not exists claims (
    id integer primary key,
    product text not null,
    text text not null,
    disclosure text not null default '',
    expires text not null default '',
    retired integer not null default 0
);
create table if not exists assets (
    id integer primary key,
    title text not null,
    product text not null,
    channel text not null,
    owner text not null,
    status text not null default 'draft',
    version integer not null default 1,
    updated text not null
);
create table if not exists versions (
    asset_id integer not null references assets(id),
    num integer not null,
    body text not null,
    created text not null,
    primary key (asset_id, num)
);
create table if not exists affiliates (
    id integer primary key,
    name text not null unique
);
create table if not exists placements (
    id integer primary key,
    asset_id integer not null references assets(id),
    version integer not null,
    affiliate_id integer not null references affiliates(id),
    url text not null,
    removed integer not null default 0
);
create table if not exists events (
    id integer primary key,
    at text not null,
    who text not null,
    action text not null,
    asset_id integer,
    version integer,
    note text not null default ''
);
"""


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("pragma foreign_keys = on")
    return conn


def setup(path):
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def log(conn, who, action, asset_id=None, version=None, note=""):
    conn.execute(
        "insert into events (at, who, action, asset_id, version, note) values (?,?,?,?,?,?)",
        (now(), who, action, asset_id, version, note),
    )

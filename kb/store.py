"""知识库 SQLite 存储层。

定位：items 表只是 mods/*.jar 的**派生缓存**，删掉可完整重建，不构成任何一份真相。
因此每次操作各自 connect/close，不共享模块级连接，也不用 check_same_thread=False
（builder 在 asyncio.to_thread 线程写，查询工具在事件循环线程读）。
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from collections.abc import Iterable
from typing import Any, Optional

SCHEMA_VERSION = 3

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  item_id TEXT PRIMARY KEY,
  namespace TEXT NOT NULL,
  path TEXT NOT NULL,
  kind TEXT NOT NULL,
  has_item INTEGER,
  has_item_guess INTEGER NOT NULL DEFAULT 0,
  name_en TEXT,
  name_zh TEXT,
  zh_source TEXT,
  mod_name TEXT
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE TABLE IF NOT EXISTS recipe (
  id INTEGER PRIMARY KEY,
  recipe_id TEXT NOT NULL UNIQUE,
  recipe_type TEXT NOT NULL,
  source_jar TEXT,
  time_ticks INTEGER,
  xp REAL,
  energy REAL,
  conditional TEXT NOT NULL DEFAULT 'passed',
  parsed INTEGER NOT NULL DEFAULT 1,
  raw_json TEXT
);
CREATE TABLE IF NOT EXISTS recipe_input (
  recipe_pk INTEGER NOT NULL REFERENCES recipe(id) ON DELETE CASCADE,
  slot INTEGER NOT NULL,
  role TEXT NOT NULL,
  kind TEXT NOT NULL,
  ref TEXT NOT NULL,
  count INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (recipe_pk, slot, role, kind, ref)
);
CREATE TABLE IF NOT EXISTS recipe_output (
  recipe_pk INTEGER NOT NULL REFERENCES recipe(id) ON DELETE CASCADE,
  slot INTEGER NOT NULL,
  kind TEXT NOT NULL,
  ref TEXT NOT NULL,
  count_min INTEGER NOT NULL DEFAULT 1,
  count_max INTEGER NOT NULL DEFAULT 1,
  chance REAL NOT NULL DEFAULT 1.0,
  PRIMARY KEY (recipe_pk, slot)
);
CREATE TABLE IF NOT EXISTS item_tag (
  tag TEXT NOT NULL,
  item_id TEXT NOT NULL,
  PRIMARY KEY (tag, item_id)
);
CREATE TABLE IF NOT EXISTS fluid_tag (
  tag TEXT NOT NULL,
  fluid_id TEXT NOT NULL,
  PRIMARY KEY (tag, fluid_id)
);
CREATE TABLE IF NOT EXISTS gas_tag (
  tag TEXT NOT NULL,
  gas_id TEXT NOT NULL,
  PRIMARY KEY (tag, gas_id)
);
CREATE INDEX IF NOT EXISTS ix_in_ref ON recipe_input(ref);
CREATE INDEX IF NOT EXISTS ix_in_tag ON recipe_input(kind, ref);
CREATE INDEX IF NOT EXISTS ix_out_ref ON recipe_output(ref);
CREATE INDEX IF NOT EXISTS ix_rec_type ON recipe(recipe_type);
CREATE INDEX IF NOT EXISTS ix_tag_item ON item_tag(item_id);
CREATE INDEX IF NOT EXISTS ix_fluid_tag_fluid ON fluid_tag(fluid_id);
CREATE INDEX IF NOT EXISTS ix_gas_tag_gas ON gas_tag(gas_id);
"""


@contextmanager
def _connect(db_path: str):
    conn = sqlite3.connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


def is_built(db_path: str) -> bool:
    """库文件存在且 meta 里有构建时间，才算已构建。"""
    if not os.path.isfile(db_path):
        return False
    try:
        with _connect(db_path) as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = 'build_time'").fetchone()
        return bool(row)
    except sqlite3.Error:
        return False


def write(db_path: str, rows: Iterable[dict[str, Any]], meta: dict[str, Any]):
    """全量重建：单事务内 DELETE + executemany，重复重建不会长出重复行。"""
    os.makedirs(os.path.dirname(os.path.abspath(db_path)) or ".", exist_ok=True)
    with _connect(db_path) as conn:
        conn.executescript(_SCHEMA)
        conn.execute("DELETE FROM items")
        conn.execute("DELETE FROM meta")
        conn.executemany(
            "INSERT INTO items VALUES (?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    r["id"],
                    r["namespace"],
                    r["path"],
                    r["kind"],
                    r.get("has_item"),
                    int(r.get("has_item_guess") or 0),
                    r.get("name_en"),
                    r.get("name_zh"),
                    r.get("zh_source"),
                    r.get("mod_name"),
                )
                for r in rows
            ],
        )
        conn.executemany(
            "INSERT INTO meta VALUES (?,?)",
            [(k, json.dumps(v, ensure_ascii=False)) for k, v in meta.items()],
        )
        conn.commit()


def load_meta(db_path: str) -> Optional[dict[str, Any]]:
    """读取 meta 表；库不存在或为空返回 None。"""
    if not os.path.isfile(db_path):
        return None
    try:
        with _connect(db_path) as conn:
            rows = conn.execute("SELECT key, value FROM meta").fetchall()
    except sqlite3.Error:
        return None
    if not rows:
        return None
    out: dict[str, Any] = {}
    for key, value in rows:
        try:
            out[key] = json.loads(value)
        except (TypeError, ValueError):
            out[key] = value
    return out


def write_recipes(db_path: str, recipes: list[dict[str, Any]],
                  item_tags: list[tuple[str, str]],
                  fluid_tags: list[tuple[str, str]],
                  gas_tags: list[tuple[str, str]]) -> None:
    """全量重建配方表：单事务 DELETE + 批量插入，重复重建不会长出重复行。

    recipes 里每条记录自带 inputs / outputs 列表；主键由本函数按顺序分配，
    避免依赖 sqlite 的 lastrowid（批量插入更快，也更容易保证一致性）。
    """
    os.makedirs(os.path.dirname(os.path.abspath(db_path)) or ".", exist_ok=True)
    recipe_rows = []
    input_rows = []
    output_rows = []
    for pk, rec in enumerate(recipes, start=1):
        recipe_rows.append((
            pk,
            rec["recipe_id"],
            rec["recipe_type"],
            rec.get("source_jar"),
            rec.get("time_ticks"),
            rec.get("xp"),
            rec.get("energy"),
            rec.get("conditional", "passed"),
            int(rec.get("parsed", 1)),
            rec.get("raw_json"),
        ))
        for slot, inp in enumerate(rec.get("inputs") or []):
            input_rows.append((
                pk, slot, inp["role"], inp["kind"], inp["ref"], int(inp.get("count", 1)),
            ))
        for slot, out in enumerate(rec.get("outputs") or []):
            output_rows.append((
                pk, slot, out["kind"], out["ref"],
                int(out.get("count_min", 1)), int(out.get("count_max", 1)),
                float(out.get("chance", 1.0)),
            ))
    with _connect(db_path) as conn:
        conn.executescript(_SCHEMA)
        conn.execute("DELETE FROM recipe_input")
        conn.execute("DELETE FROM recipe_output")
        conn.execute("DELETE FROM recipe")
        conn.execute("DELETE FROM item_tag")
        conn.execute("DELETE FROM fluid_tag")
        conn.execute("DELETE FROM gas_tag")
        conn.executemany(
            "INSERT INTO recipe VALUES (?,?,?,?,?,?,?,?,?,?)", recipe_rows)
        conn.executemany(
            "INSERT INTO recipe_input VALUES (?,?,?,?,?,?)", input_rows)
        conn.executemany(
            "INSERT INTO recipe_output VALUES (?,?,?,?,?,?,?)", output_rows)
        conn.executemany("INSERT INTO item_tag VALUES (?,?)", item_tags)
        conn.executemany("INSERT INTO fluid_tag VALUES (?,?)", fluid_tags)
        conn.executemany("INSERT INTO gas_tag VALUES (?,?)", gas_tags)
        conn.commit()


def search(db_path: str, keyword: str, limit: int = 10) -> list[dict[str, Any]]:
    """中文名 / 英文名 / 完整 ID 模糊搜索，排序：完全匹配 > 前缀 > 包含。"""
    kw = (keyword or "").strip()
    if not kw:
        return []
    try:
        limit = max(1, min(int(limit), 50))
    except (TypeError, ValueError):
        limit = 10
    # LIKE 里的 % / _ 要转义，否则 "diamond_sword" 里的下划线会被当通配符
    like = kw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    exact = kw
    prefix = like + "%"
    contains = "%" + like + "%"
    sql = """
    SELECT item_id, namespace, path, kind, has_item, has_item_guess,
           name_en, name_zh, zh_source, mod_name
    FROM items
    WHERE item_id LIKE ? ESCAPE '\\' OR name_zh LIKE ? ESCAPE '\\' OR name_en LIKE ? ESCAPE '\\'
    ORDER BY CASE
        WHEN item_id = ? OR name_zh = ? OR name_en = ? THEN 0
        WHEN item_id LIKE ? ESCAPE '\\' OR name_zh LIKE ? ESCAPE '\\' OR name_en LIKE ? ESCAPE '\\' THEN 1
        ELSE 2 END,
      namespace, item_id
    LIMIT ?
    """
    params = (contains, contains, contains, exact, exact, exact, prefix, prefix, prefix, limit)
    with _connect(db_path) as conn:
        cur = conn.execute(sql, params)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

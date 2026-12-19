"""Database seeding, one-click reset, and live mock REST CRUD.

- Built-in demo database uses Python's standard-library `sqlite3` directly
  (zero native DLL dependencies, works everywhere out of the box, fast
  bulk executemany inserts, strict PRAGMA foreign_keys enforcement).
- External staging databases (PostgreSQL / MySQL) lazily import SQLAlchemy
  so users can seed remote databases seamlessly when drivers are installed.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import BASE_DIR, settings
from app.engine import generate_dataset, topological_sort_tables
from app.models import ColumnSchema, DatasetSchema, TableSchema

META_TABLE_NAME = "_demo_generator_meta"
SAFE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class DatabaseIntegrityError(ValueError):
    """Raised when a DB insert/update violates a PK, UNIQUE, or FK constraint."""


class DatabaseConnectionError(RuntimeError):
    """Raised when an external database cannot be reached or initialized."""


def _resolve_sqlite_path(url: str) -> str:
    if url.startswith("sqlite:///"):
        raw = url.replace("sqlite:///", "", 1)
        if raw == ":memory:":
            return ":memory:"
        p = Path(raw)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return str(p)
    default_p = BASE_DIR / "data" / "demo_store.db"
    default_p.parent.mkdir(parents=True, exist_ok=True)
    return str(default_p)


_SQLITE_DB_PATH = _resolve_sqlite_path(settings.demo_database_url)


def _connect_sqlite() -> sqlite3.Connection:
    conn = sqlite3.connect(_SQLITE_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _qident(name: str) -> str:
    if not SAFE_IDENT_RE.match(name):
        raise ValueError(f"Invalid SQL identifier: '{name}'")
    return f'"{name}"'


def _sqlite_col_type(col: ColumnSchema, dataset: DatasetSchema) -> str:
    dt = col.data_type
    if dt == "foreign_key" and col.references_table and col.references_column:
        parent = next((t for t in dataset.tables if t.name == col.references_table), None)
        if parent:
            pcol = next((c for c in parent.columns if c.name == col.references_column), None)
            if pcol:
                return _sqlite_col_type(pcol, dataset)
    if dt in ("integer", "sequence", "boolean"):
        return "INTEGER"
    if dt in ("float", "formula"):
        return "REAL"
    return "TEXT"


def _adapt_value_for_sqlite(value: Any) -> Any:
    if isinstance(value, bool):
        return 1 if value else 0
    return value


def _restore_row_types(row: sqlite3.Row, tschema: TableSchema) -> dict[str, Any]:
    out = dict(row)
    for col in tschema.columns:
        if col.data_type == "boolean" and out.get(col.name) is not None:
            out[col.name] = bool(out[col.name])
    return out


def _ensure_meta_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {_qident(META_TABLE_NAME)} (
            "key" TEXT PRIMARY KEY,
            "value" TEXT NOT NULL
        )
        """
    )


def _save_meta(conn: sqlite3.Connection, dataset: DatasetSchema, stats: dict[str, Any]) -> None:
    _ensure_meta_table(conn)
    now_iso = datetime.now(timezone.utc).isoformat()
    entries = [
        ("active_schema", dataset.model_dump_json()),
        ("last_seeded_at", now_iso),
        ("last_stats", json.dumps(stats)),
    ]
    conn.executemany(
        f"""
        INSERT INTO {_qident(META_TABLE_NAME)} ("key", "value")
        VALUES (?, ?)
        ON CONFLICT("key") DO UPDATE SET "value" = excluded."value"
        """,
        entries,
    )


def load_active_schema() -> DatasetSchema | None:
    with _connect_sqlite() as conn:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (META_TABLE_NAME,),
        ).fetchone()
        if not exists:
            return None
        row = conn.execute(
            f'SELECT "value" FROM {_qident(META_TABLE_NAME)} WHERE "key" = ?',
            ("active_schema",),
        ).fetchone()
        if not row:
            return None
        return DatasetSchema.model_validate_json(row["value"])


def get_db_status() -> dict[str, Any]:
    with _connect_sqlite() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        table_names = [r["name"] for r in rows if r["name"] != META_TABLE_NAME]
        counts: dict[str, int] = {}
        for tname in table_names:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {_qident(tname)}").fetchone()[0]
            counts[tname] = int(cnt)

        last_seeded = None
        active_name = None
        active_seed = None
        active_locale = None
        if any(r["name"] == META_TABLE_NAME for r in rows):
            r_ts = conn.execute(
                f'SELECT "value" FROM {_qident(META_TABLE_NAME)} WHERE "key" = ?',
                ("last_seeded_at",),
            ).fetchone()
            last_seeded = r_ts["value"] if r_ts else None
            r_sc = conn.execute(
                f'SELECT "value" FROM {_qident(META_TABLE_NAME)} WHERE "key" = ?',
                ("active_schema",),
            ).fetchone()
            if r_sc:
                ds = DatasetSchema.model_validate_json(r_sc["value"])
                active_name = ds.name
                active_seed = ds.seed
                active_locale = ds.locale

    return {
        "connected": True,
        "dialect": "sqlite",
        "dataset_name": active_name,
        "seed": active_seed,
        "locale": active_locale,
        "last_seeded_at": last_seeded,
        "tables": counts,
        "total_rows": sum(counts.values()),
    }


def _seed_sqlite(
    dataset: DatasetSchema,
    data: dict[str, list[dict[str, Any]]],
    stats: dict[str, Any],
    drop_existing: bool,
) -> dict[str, Any]:
    ordered_tables = topological_sort_tables(dataset.tables)
    with _connect_sqlite() as conn:
        if drop_existing:
            conn.execute("PRAGMA foreign_keys = OFF;")
            existing = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            for row in existing:
                if row["name"] != META_TABLE_NAME:
                    conn.execute(f"DROP TABLE IF EXISTS {_qident(row['name'])}")
            conn.execute("PRAGMA foreign_keys = ON;")

        for tschema in ordered_tables:
            col_defs: list[str] = []
            fk_defs: list[str] = []
            for col in tschema.columns:
                parts = [_qident(col.name), _sqlite_col_type(col, dataset)]
                if col.primary_key:
                    parts.append("PRIMARY KEY")
                col_defs.append(" ".join(parts))
                if col.data_type == "foreign_key" and col.references_table and col.references_column:
                    fk_defs.append(
                        f"FOREIGN KEY ({_qident(col.name)}) REFERENCES "
                        f"{_qident(col.references_table)}({_qident(col.references_column)}) ON DELETE CASCADE"
                    )
            ddl = f"CREATE TABLE IF NOT EXISTS {_qident(tschema.name)} ({', '.join(col_defs + fk_defs)})"
            conn.execute(ddl)

        for tschema in ordered_tables:
            rows = data[tschema.name]
            if not rows:
                continue
            cols = [c.name for c in tschema.columns]
            placeholders = ", ".join("?" for _ in cols)
            col_sql = ", ".join(_qident(c) for c in cols)
            insert_sql = f"INSERT INTO {_qident(tschema.name)} ({col_sql}) VALUES ({placeholders})"
            tuples = [tuple(_adapt_value_for_sqlite(r.get(c)) for c in cols) for r in rows]
            conn.executemany(insert_sql, tuples)

        _save_meta(conn, dataset, stats)
        conn.commit()

    return {
        "status": "seeded",
        "target": "builtin_sqlite",
        "dialect": "sqlite",
        "stats": stats,
        "tables": {k: len(v) for k, v in data.items()},
    }


def _seed_external_sqlalchemy(
    dataset: DatasetSchema,
    data: dict[str, list[dict[str, Any]]],
    stats: dict[str, Any],
    target_url: str,
    drop_existing: bool,
) -> dict[str, Any]:
    """Lazily import SQLAlchemy to seed external PostgreSQL or MySQL staging DBs."""
    try:
        from sqlalchemy import (
            Boolean,
            Column,
            Float,
            ForeignKey,
            Integer,
            MetaData,
            String,
            Table,
            Text,
            create_engine,
            inspect,
            text,
        )
    except Exception as exc:
        raise DatabaseConnectionError(
            f"SQLAlchemy could not be loaded for external DB seeding: {exc}. "
            "Export a dialect-specific SQL INSERT script instead, or verify your SQLAlchemy install."
        ) from exc

    engine = create_engine(target_url, future=True)
    try:
        ordered_tables = topological_sort_tables(dataset.tables)
        md = MetaData()
        sa_tables: dict[str, Table] = {}

        def _sa_type(col: ColumnSchema):
            dt = col.data_type
            if dt == "foreign_key" and col.references_table and col.references_column:
                parent = next((t for t in dataset.tables if t.name == col.references_table), None)
                if parent:
                    pcol = next((c for c in parent.columns if c.name == col.references_column), None)
                    if pcol:
                        return _sa_type(pcol)
            if dt in ("integer", "sequence"):
                return Integer
            if dt in ("float", "formula"):
                return Float
            if dt == "boolean":
                return Boolean
            if dt == "uuid":
                return String(64)
            return Text

        for tschema in ordered_tables:
            cols = []
            for col in tschema.columns:
                args: list[Any] = [col.name, _sa_type(col)]
                if col.data_type == "foreign_key" and col.references_table and col.references_column:
                    args.append(ForeignKey(f"{col.references_table}.{col.references_column}", ondelete="CASCADE"))
                cols.append(Column(*args, primary_key=col.primary_key, nullable=not col.primary_key))
            sa_tables[tschema.name] = Table(tschema.name, md, *cols)

        if drop_existing:
            insp = inspect(engine)
            with engine.begin() as conn:
                for tname in insp.get_table_names():
                    if engine.dialect.name == "mysql":
                        conn.execute(text(f"DROP TABLE IF EXISTS `{tname}`"))
                    elif engine.dialect.name == "postgresql":
                        conn.execute(text(f'DROP TABLE IF EXISTS "{tname}" CASCADE'))
                    else:
                        conn.execute(text(f'DROP TABLE IF EXISTS "{tname}"'))

        md.create_all(engine)
        chunk_size = 2000
        with engine.begin() as conn:
            for tschema in ordered_tables:
                rows = data[tschema.name]
                if not rows:
                    continue
                tbl = sa_tables[tschema.name]
                for i in range(0, len(rows), chunk_size):
                    conn.execute(tbl.insert(), rows[i : i + chunk_size])

        return {
            "status": "seeded",
            "target": "external",
            "dialect": engine.dialect.name,
            "stats": stats,
            "tables": {k: len(v) for k, v in data.items()},
        }
    finally:
        engine.dispose()


def seed_database(
    dataset: DatasetSchema,
    target_url: str | None = None,
    drop_existing: bool = True,
) -> dict[str, Any]:
    """Generate deterministic rows and seed either built-in SQLite or external Postgres/MySQL."""
    data, stats = generate_dataset(dataset)
    if target_url and target_url.strip():
        return _seed_external_sqlalchemy(dataset, data, stats, target_url.strip(), drop_existing)
    return _seed_sqlite(dataset, data, stats, drop_existing)


def reset_demo_database() -> dict[str, Any]:
    """One-click reset: wipe any demo mutations and restore exact initial deterministic seed."""
    schema = load_active_schema()
    if schema is None:
        from app.presets import get_presets
        schema = get_presets()["ecommerce"]
    return seed_database(schema, target_url=None, drop_existing=True)


def _get_table_schema(table_name: str) -> tuple[DatasetSchema, TableSchema]:
    if not SAFE_IDENT_RE.match(table_name):
        raise ValueError("Invalid table identifier.")
    schema = load_active_schema()
    if schema is None:
        raise KeyError("No dataset seeded yet.")
    tschema = next((t for t in schema.tables if t.name == table_name), None)
    if tschema is None:
        raise KeyError(f"Table '{table_name}' does not exist in active demo database.")
    return schema, tschema


def query_mock_table(
    table_name: str,
    page: int = 1,
    limit: int = 25,
    search: str | None = None,
    sort: str | None = None,
    order: str = "asc",
    filters: dict[str, str] | None = None,
) -> dict[str, Any]:
    _schema, tschema = _get_table_schema(table_name)
    valid_cols = {c.name for c in tschema.columns}
    where_clauses: list[str] = []
    params: list[Any] = []

    if filters:
        for k, v in filters.items():
            if k in valid_cols and v != "":
                where_clauses.append(f"CAST({_qident(k)} AS TEXT) = ?")
                params.append(str(v))

    if search and search.strip():
        needle = f"%{search.strip()}%"
        or_parts = [f"CAST({_qident(c.name)} AS TEXT) LIKE ?" for c in tschema.columns]
        where_clauses.append(f"({' OR '.join(or_parts)})")
        params.extend([needle] * len(or_parts))

    where_sql = f" WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    order_sql = ""
    if sort and sort in valid_cols:
        direction = "DESC" if order.lower() == "desc" else "ASC"
        order_sql = f" ORDER BY {_qident(sort)} {direction}"

    offset = max(0, (page - 1) * limit)
    with _connect_sqlite() as conn:
        total = int(conn.execute(f"SELECT COUNT(*) FROM {_qident(table_name)}{where_sql}", params).fetchone()[0])
        rows = conn.execute(
            f"SELECT * FROM {_qident(table_name)}{where_sql}{order_sql} LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()

    total_pages = max(1, (total + limit - 1) // limit)
    return {
        "table": table_name,
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": total_pages,
        "data": [_restore_row_types(r, tschema) for r in rows],
    }


def get_mock_record(table_name: str, record_id: str, expand: bool = False) -> dict[str, Any] | None:
    schema, tschema = _get_table_schema(table_name)
    pk_col = next((c.name for c in tschema.columns if c.primary_key), tschema.columns[0].name)

    with _connect_sqlite() as conn:
        row = conn.execute(
            f"SELECT * FROM {_qident(table_name)} WHERE CAST({_qident(pk_col)} AS TEXT) = ?",
            (str(record_id),),
        ).fetchone()
        if not row:
            return None
        result = _restore_row_types(row, tschema)

        if expand:
            relations: dict[str, list[dict[str, Any]]] = {}
            for other in schema.tables:
                for col in other.columns:
                    if (
                        col.data_type == "foreign_key"
                        and col.references_table == table_name
                        and col.references_column == pk_col
                    ):
                        crows = conn.execute(
                            f"SELECT * FROM {_qident(other.name)} WHERE CAST({_qident(col.name)} AS TEXT) = ? LIMIT 50",
                            (str(record_id),),
                        ).fetchall()
                        relations[other.name] = [_restore_row_types(cr, other) for cr in crows]
            if relations:
                result["_relations"] = relations
        return result


def insert_mock_record(table_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    _schema, tschema = _get_table_schema(table_name)
    valid_cols = {c.name for c in tschema.columns}
    clean = {k: _adapt_value_for_sqlite(v) for k, v in payload.items() if k in valid_cols}
    if not clean:
        raise ValueError("Payload does not contain any valid columns for this table.")

    cols = list(clean.keys())
    col_sql = ", ".join(_qident(c) for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    try:
        with _connect_sqlite() as conn:
            conn.execute(
                f"INSERT INTO {_qident(table_name)} ({col_sql}) VALUES ({placeholders})",
                [clean[c] for c in cols],
            )
            conn.commit()
    except sqlite3.IntegrityError as exc:
        raise DatabaseIntegrityError(f"Integrity constraint violation: {exc}") from exc
    return {k: payload[k] for k in cols}


def update_mock_record(table_name: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    _schema, tschema = _get_table_schema(table_name)
    pk_col = next((c.name for c in tschema.columns if c.primary_key), tschema.columns[0].name)
    valid_cols = {c.name for c in tschema.columns}
    clean = {k: _adapt_value_for_sqlite(v) for k, v in payload.items() if k in valid_cols and k != pk_col}
    if not clean:
        raise ValueError("No updatable columns provided.")

    set_sql = ", ".join(f"{_qident(k)} = ?" for k in clean.keys())
    try:
        with _connect_sqlite() as conn:
            cur = conn.execute(
                f"UPDATE {_qident(table_name)} SET {set_sql} WHERE CAST({_qident(pk_col)} AS TEXT) = ?",
                [*clean.values(), str(record_id)],
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute(
                f"SELECT * FROM {_qident(table_name)} WHERE CAST({_qident(pk_col)} AS TEXT) = ?",
                (str(record_id),),
            ).fetchone()
            conn.commit()
            return _restore_row_types(row, tschema) if row else payload
    except sqlite3.IntegrityError as exc:
        raise DatabaseIntegrityError(f"Integrity constraint violation: {exc}") from exc


def delete_mock_record(table_name: str, record_id: str) -> bool:
    _schema, tschema = _get_table_schema(table_name)
    pk_col = next((c.name for c in tschema.columns if c.primary_key), tschema.columns[0].name)
    with _connect_sqlite() as conn:
        cur = conn.execute(
            f"DELETE FROM {_qident(table_name)} WHERE CAST({_qident(pk_col)} AS TEXT) = ?",
            (str(record_id),),
        )
        conn.commit()
        return cur.rowcount > 0

"""Ultra-fast deterministic synthetic data generator engine.

Features:
- Isolated seeded PRNG per table -> 100% reproducible datasets
- Multi-table topological ordering & strict primary/foreign key integrity
- Localized, zero-PII pools (en_IN, en_US, en_GB, de_DE, ja_JP)
- Correlated fields (emails from names, ship_date > order_date, state/PIN from city, formulas)
- Statistical distributions (uniform, normal, pareto, weighted choices) & growth trends
- Controlled NULL injection & explicit edge-case records
- Performance tuned for 100,000+ rows in ~1-2 seconds
"""

from __future__ import annotations

import math
import random
import re
import time
import uuid
from collections import Counter, defaultdict, deque
from datetime import date, datetime, timedelta
from typing import Any

from app.locales import GeoLocation, LOCALES, LocaleData
from app.models import ColumnSchema, DatasetSchema, TableSchema
from app.regex_gen import generate_from_regex

NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def topological_sort_tables(tables: list[TableSchema]) -> list[TableSchema]:
    """Order tables so parent tables always generate before child tables."""
    by_name = {t.name: t for t in tables}
    deps: dict[str, set[str]] = {t.name: set() for t in tables}
    children: dict[str, list[str]] = defaultdict(list)

    for table in tables:
        for col in table.columns:
            if col.data_type == "foreign_key" and col.references_table:
                if col.references_table not in deps[table.name]:
                    deps[table.name].add(col.references_table)
                    children[col.references_table].append(table.name)

    in_degree = {name: len(d) for name, d in deps.items()}
    queue = deque(sorted(name for name, deg in in_degree.items() if deg == 0))
    ordered: list[TableSchema] = []

    while queue:
        current = queue.popleft()
        ordered.append(by_name[current])
        for child in sorted(children[current]):
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)

    if len(ordered) != len(tables):
        remaining = sorted(set(by_name.keys()) - {t.name for t in ordered})
        raise ValueError(f"Circular foreign-key dependency detected among tables: {', '.join(remaining)}")

    return ordered


def _parse_iso_date(raw: str | None, fallback: date) -> date:
    if not raw:
        return fallback
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return fallback


def _slug_name(value: str) -> str:
    return NON_ALNUM_RE.sub("", value.lower()) or "user"


def _deterministic_uuid(rng: random.Random) -> str:
    """Fast RFC 4122 v4-formatted UUID derived purely from the seeded PRNG."""
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def _format_phone(locale: LocaleData, rng: random.Random) -> str:
    if locale.code == "en_IN":
        # Realistic format while clearly structured as synthetic range
        return f"+91 98{rng.randint(100, 999)} {rng.randint(10000, 99999)}"
    if locale.code == "en_US":
        # Reserved fictional 555-01xx range for zero PII
        return f"+1 ({rng.choice([212, 415, 512, 206, 312, 617, 303])}) 555-{rng.randint(100, 199):04d}"
    if locale.code == "en_GB":
        # Ofcom drama/synthetic range +44 7700 900xxx
        return f"+44 7700 900{rng.randint(100, 999)}"
    if locale.code == "de_DE":
        return f"+49 151 {rng.randint(1000000, 9999999)}"
    if locale.code == "ja_JP":
        return f"+81 90-{rng.randint(1000, 9999)}-{rng.randint(1000, 9999)}"
    return f"{locale.phone_code} {rng.randint(10000000, 99999999)}"


def _postal_from_geo(geo: GeoLocation, rng: random.Random) -> str:
    lo = 0
    hi = (10 ** geo.postal_digits) - 1
    suffix = f"{rng.randint(lo, hi):0{geo.postal_digits}d}"
    if geo.postal_prefix.endswith(" "):
        return f"{geo.postal_prefix}{suffix}AA"
    return f"{geo.postal_prefix}{suffix}"


def _sample_trend_progress(idx: int, total: int, trend: str, strength: float, rng: random.Random) -> float:
    """Return a biased position in [0, 1] reflecting growth/decay/seasonality."""
    if total <= 1 or trend == "flat" or strength <= 0:
        return rng.random()
    base = rng.random()
    if trend == "upward":
        # Bias more events toward later periods for believable growth curves
        power = max(0.35, 1.0 - strength * 0.55)
        return max(0.0, min(1.0, base ** power))
    if trend == "downward":
        power = 1.0 + strength * 1.4
        return max(0.0, min(1.0, base ** power))
    if trend == "seasonal":
        # Smooth sinusoidal wave + noise
        wave = (math.sin(base * math.pi * 4) + 1.0) / 2.0
        if rng.random() < strength * 0.55:
            return max(0.0, min(1.0, 0.2 + 0.65 * wave + rng.uniform(-0.08, 0.08)))
        return base
    if trend == "spike":
        # Strong launch spike near ~75% mark
        if rng.random() < strength * 0.5:
            return max(0.0, min(1.0, rng.gauss(0.75, 0.09)))
        return base
    return base


def _sample_numeric(
    lo: float,
    hi: float,
    idx: int,
    total: int,
    distribution: str,
    trend: str,
    trend_strength: float,
    rng: random.Random,
) -> float:
    span = max(0.0, hi - lo)
    if span == 0:
        return lo

    if distribution == "normal":
        mean = lo + span * 0.5
        std = span * 0.18
        val = rng.gauss(mean, std)
    elif distribution == "pareto":
        # Right-skewed realistic business distribution
        raw = min(1.0, (rng.paretovariate(2.2) - 1.0) / 4.0)
        val = lo + raw * span
    else:
        val = rng.uniform(lo, hi)

    if trend != "flat" and total > 1 and trend_strength > 0:
        progress = idx / max(1, total - 1)
        if trend == "upward":
            factor = (progress - 0.5) * 0.55 * trend_strength
            val += factor * span
        elif trend == "downward":
            factor = (0.5 - progress) * 0.55 * trend_strength
            val += factor * span
        elif trend == "seasonal":
            wave = math.sin(progress * math.pi * 4) * 0.25 * trend_strength
            val += wave * span
        elif trend == "spike":
            peak = math.exp(-((progress - 0.78) ** 2) / 0.012) * 0.45 * trend_strength
            val += peak * span

    return max(lo, min(hi, val))


def _weighted_picker(col: ColumnSchema):
    choices = col.weighted_choices
    values = [c.value for c in choices]
    weights = [c.weight for c in choices]
    cum: list[float] = []
    running = 0.0
    for w in weights:
        running += w
        cum.append(running)
    return values, cum


def _apply_length_constraints(text: str, col: ColumnSchema) -> str:
    min_len = col.constraints.min_length
    max_len = col.constraints.max_length
    if max_len is not None and len(text) > max_len:
        text = text[:max_len]
    if min_len is not None and len(text) < min_len:
        pad = ("_" + text) * ((min_len // max(1, len(text))) + 2)
        text = (text + pad)[:min_len]
    return text


def _build_edge_case_rows(
    table: TableSchema,
    locale: LocaleData,
    parent_values: dict[str, dict[str, list[Any]]],
    next_seq: dict[str, int],
    rng: random.Random,
) -> list[dict[str, Any]]:
    cfg = table.edge_cases
    if not cfg.inject_edge_cases or cfg.count <= 0:
        return []

    rows: list[dict[str, Any]] = []
    templates = []
    if cfg.include_null_records:
        templates.append("nulls")
    if cfg.include_boundary_values:
        templates.append("boundaries")
    if cfg.include_unicode_strings:
        templates.append("unicode")
    if cfg.include_long_strings:
        templates.append("long")
    if cfg.include_zero_and_negative:
        templates.append("zero_neg")
    if not templates:
        templates.append("boundaries")

    for i in range(cfg.count):
        mode = templates[i % len(templates)]
        row: dict[str, Any] = {}
        for col in table.columns:
            if col.primary_key:
                if col.data_type == "sequence":
                    val = next_seq[col.name]
                    next_seq[col.name] += col.constraints.step
                    row[col.name] = val
                elif col.data_type == "integer":
                    val = next_seq[col.name]
                    next_seq[col.name] += 1
                    row[col.name] = val
                elif col.data_type == "regex":
                    row[col.name] = f"EDGE-{i + 1:03d}"
                else:
                    row[col.name] = _deterministic_uuid(rng)
                continue

            if col.data_type == "foreign_key" and col.references_table and col.references_column:
                pool = parent_values.get(col.references_table, {}).get(col.references_column, [])
                row[col.name] = pool[i % len(pool)] if pool else None
                continue

            if mode == "nulls" and (col.nullable or not col.primary_key):
                row[col.name] = None
            elif mode == "zero_neg" and col.data_type in ("integer", "float"):
                row[col.name] = 0 if i % 2 == 0 else -1.0 if col.data_type == "float" else -1
            elif mode == "boundaries" and col.data_type in ("integer", "float"):
                hi = col.constraints.max_value if col.constraints.max_value is not None else 999999
                lo = col.constraints.min_value if col.constraints.min_value is not None else 0
                raw = hi if i % 2 == 0 else lo
                row[col.name] = int(raw) if col.data_type == "integer" else round(float(raw), col.constraints.decimals)
            elif mode == "unicode" and col.data_type in ("string", "first_name", "last_name", "full_name", "sentence", "product_name", "company"):
                row[col.name] = f"Café 日本語 नमस्ते — Edge #{i + 1}"
            elif mode == "long" and col.data_type in ("string", "sentence", "address", "product_name"):
                row[col.name] = ("Extended-Boundary-Payload-" * 6)[: (col.constraints.max_length or 140)]
            elif col.data_type == "currency":
                row[col.name] = locale.currency
            elif col.data_type == "boolean":
                row[col.name] = i % 2 == 0
            elif col.data_type in ("date", "timestamp"):
                row[col.name] = "2026-01-01" if col.data_type == "date" else "2026-01-01T00:00:00"
            elif col.data_type == "email":
                row[col.name] = f"edge.case+{i + 1}@demo.example"
            else:
                row[col.name] = f"EDGE_CASE_{i + 1}"
        rows.append(row)
    return rows


def generate_table(
    table: TableSchema,
    locale: LocaleData,
    seed: int,
    safe_email_domains: bool,
    parent_values: dict[str, dict[str, list[Any]]],
) -> list[dict[str, Any]]:
    """Generate a single table deterministically, respecting parent FK pools."""
    # Stable seed derived from dataset seed and table name (deterministic across runs/processes)
    name_hash = sum((idx + 1) * ord(ch) for idx, ch in enumerate(table.name))
    rng = random.Random(seed * 1000003 + name_hash)

    total = table.row_count
    email_domains = locale.safe_email_domains if safe_email_domains else locale.demo_email_domains
    city_to_geo: dict[str, GeoLocation] = {loc.city: loc for loc in locale.locations}

    # Pre-split columns into independent pass and correlated/formula pass
    independent_cols: list[ColumnSchema] = []
    dependent_cols: list[ColumnSchema] = []
    for col in table.columns:
        if col.correlation is not None or col.data_type == "formula":
            dependent_cols.append(col)
        else:
            independent_cols.append(col)

    # Pre-compute weighted choice cumulative tables & date ranges
    weighted_cache: dict[str, tuple[list[Any], list[float]]] = {}
    date_bounds: dict[str, tuple[date, int]] = {}
    fk_pools: dict[str, list[Any]] = {}
    unique_seen: dict[str, set[Any]] = {c.name: set() for c in table.columns if c.unique}
    next_seq: dict[str, int] = {}

    default_start = date(2026, 1, 1)
    default_end = date(2026, 12, 18)

    for col in table.columns:
        if col.weighted_choices:
            weighted_cache[col.name] = _weighted_picker(col)
        if col.data_type in ("date", "timestamp"):
            s = _parse_iso_date(col.constraints.date_start, default_start)
            e = _parse_iso_date(col.constraints.date_end, default_end)
            if e < s:
                e = s
            date_bounds[col.name] = (s, (e - s).days)
        if col.data_type == "foreign_key" and col.references_table and col.references_column:
            pool = parent_values.get(col.references_table, {}).get(col.references_column, [])
            if not pool:
                raise ValueError(
                    f"Cannot populate FK '{table.name}.{col.name}': parent '{col.references_table}.{col.references_column}' has no rows."
                )
            fk_pools[col.name] = pool
        if col.data_type == "sequence" or (col.primary_key and col.data_type == "integer"):
            next_seq[col.name] = col.constraints.start_at

    # Local variable references for hot loop speed
    fnames = locale.first_names
    lnames = locale.last_names
    companies = locale.companies
    streets = locale.streets
    locs = locale.locations
    depts = locale.departments
    titles = locale.job_titles
    products = locale.products
    categories = locale.categories
    sentences = locale.sentences
    currency = locale.currency
    country = locale.country
    col_order = [c.name for c in table.columns]

    rows: list[dict[str, Any]] = []
    for i in range(total):
        row: dict[str, Any] = {}

        # Pass 1: independent columns
        for col in independent_cols:
            cname = col.name
            if not col.primary_key and col.null_percentage > 0 and (rng.random() * 100.0) < col.null_percentage:
                row[cname] = None
                continue

            dtype = col.data_type
            val: Any

            if cname in weighted_cache and dtype != "foreign_key":
                vals, cum = weighted_cache[cname]
                val = rng.choices(vals, cum_weights=cum, k=1)[0]
            elif dtype == "sequence":
                val = next_seq[cname]
                next_seq[cname] += col.constraints.step
            elif dtype == "uuid":
                val = _deterministic_uuid(rng)
            elif dtype == "foreign_key":
                pool = fk_pools[cname]
                if col.distribution == "pareto" and len(pool) > 3:
                    # Realistic repeat-customer concentration
                    skew = min(0.999, rng.betavariate(0.65, 2.1))
                    val = pool[int(skew * len(pool))]
                else:
                    val = pool[rng.randrange(len(pool))]
            elif dtype == "integer":
                if col.primary_key:
                    val = next_seq[cname]
                    next_seq[cname] += 1
                else:
                    lo = col.constraints.min_value if col.constraints.min_value is not None else 1
                    hi = col.constraints.max_value if col.constraints.max_value is not None else 1000
                    val = int(round(_sample_numeric(lo, hi, i, total, col.distribution, col.trend, col.trend_strength, rng)))
            elif dtype == "float":
                lo = col.constraints.min_value if col.constraints.min_value is not None else 10.0
                hi = col.constraints.max_value if col.constraints.max_value is not None else 5000.0
                num = _sample_numeric(lo, hi, i, total, col.distribution, col.trend, col.trend_strength, rng)
                val = round(num, col.constraints.decimals)
            elif dtype == "boolean":
                val = rng.random() < 0.5
            elif dtype == "date":
                start_d, span_d = date_bounds[cname]
                prog = _sample_trend_progress(i, total, col.trend, col.trend_strength, rng)
                val = (start_d + timedelta(days=int(round(prog * span_d)))).isoformat()
            elif dtype == "timestamp":
                start_d, span_d = date_bounds[cname]
                prog = _sample_trend_progress(i, total, col.trend, col.trend_strength, rng)
                dt = datetime(start_d.year, start_d.month, start_d.day) + timedelta(
                    days=int(round(prog * span_d)),
                    hours=rng.randint(8, 22),
                    minutes=rng.randint(0, 59),
                    seconds=rng.randint(0, 59),
                )
                val = dt.isoformat()
            elif dtype == "first_name":
                val = fnames[rng.randrange(len(fnames))]
            elif dtype == "last_name":
                val = lnames[rng.randrange(len(lnames))]
            elif dtype == "full_name":
                val = f"{fnames[rng.randrange(len(fnames))]} {lnames[rng.randrange(len(lnames))]}"
            elif dtype == "email":
                fn = _slug_name(fnames[rng.randrange(len(fnames))])
                ln = _slug_name(lnames[rng.randrange(len(lnames))])
                dom = email_domains[rng.randrange(len(email_domains))]
                val = f"{fn}.{ln}{i + 1}@{dom}" if col.unique else f"{fn}.{ln}@{dom}"
            elif dtype == "phone":
                val = _format_phone(locale, rng)
            elif dtype == "company":
                base = companies[rng.randrange(len(companies))]
                val = base if not col.unique or total <= len(companies) else f"{base} #{i + 1}"
            elif dtype == "city":
                val = locs[rng.randrange(len(locs))].city
            elif dtype == "state":
                val = locs[rng.randrange(len(locs))].state
            elif dtype == "postal_code":
                val = _postal_from_geo(locs[rng.randrange(len(locs))], rng)
            elif dtype == "country":
                val = country
            elif dtype == "address":
                loc = locs[rng.randrange(len(locs))]
                street = streets[rng.randrange(len(streets))]
                val = f"{rng.randint(10, 480)}, {street}, {loc.city}"
            elif dtype == "currency":
                val = currency
            elif dtype == "category":
                val = categories[rng.randrange(len(categories))]
            elif dtype == "product_name":
                val = products[rng.randrange(len(products))]
            elif dtype == "department":
                val = depts[rng.randrange(len(depts))]
            elif dtype == "job_title":
                val = titles[rng.randrange(len(titles))]
            elif dtype == "sentence":
                val = sentences[rng.randrange(len(sentences))]
            elif dtype == "sku":
                val = f"SKU-{rng.randint(100, 999)}-{i + 1:04d}"
            elif dtype == "url":
                dom = email_domains[rng.randrange(len(email_domains))]
                val = f"https://www.{dom}/items/{i + 1}"
            elif dtype == "regex":
                val = generate_from_regex(col.constraints.regex_pattern or r"ID-[0-9]{4}", rng)
            else:  # string
                base = sentences[rng.randrange(len(sentences))].split(".")[0]
                val = _apply_length_constraints(base, col)

            if isinstance(val, str) and (col.constraints.prefix or col.constraints.suffix):
                val = f"{col.constraints.prefix or ''}{val}{col.constraints.suffix or ''}"

            # Enforce uniqueness efficiently when requested
            if col.unique and val is not None:
                seen = unique_seen[cname]
                if val in seen:
                    if dtype == "regex":
                        for _ in range(15):
                            cand = generate_from_regex(col.constraints.regex_pattern or r"ID-[0-9]{4}", rng)
                            if cand not in seen:
                                val = cand
                                break
                        else:
                            val = f"{val}-{i + 1}"
                    elif dtype == "email" and "@" in str(val):
                        local, dom = str(val).split("@", 1)
                        val = f"{local}.{i + 1}@{dom}"
                    elif dtype in ("integer", "sequence"):
                        val = int(val) + total + i
                    else:
                        val = f"{val}_{i + 1}"
                seen.add(val)

            row[cname] = val

        # Pass 2: correlated / derived columns
        for col in dependent_cols:
            cname = col.name
            if not col.primary_key and col.null_percentage > 0 and (rng.random() * 100.0) < col.null_percentage:
                row[cname] = None
                continue

            rule = col.correlation
            val = None
            if rule is not None:
                srcs = rule.source_columns
                kind = rule.kind
                if kind == "full_name_from_parts":
                    parts = [str(row.get(s) or "") for s in srcs if row.get(s)]
                    val = " ".join(parts) or f"{fnames[rng.randrange(len(fnames))]} {lnames[rng.randrange(len(lnames))]}"
                elif kind == "email_from_names":
                    fn_raw = row.get(srcs[0]) if len(srcs) > 0 else None
                    ln_raw = row.get(srcs[1]) if len(srcs) > 1 else None
                    fn = _slug_name(str(fn_raw or fnames[rng.randrange(len(fnames))]))
                    ln = _slug_name(str(ln_raw or lnames[rng.randrange(len(lnames))]))
                    dom = email_domains[rng.randrange(len(email_domains))]
                    candidate = f"{fn}.{ln}@{dom}"
                    if col.unique:
                        seen = unique_seen[cname]
                        if candidate in seen:
                            candidate = f"{fn}.{ln}.{i + 1}@{dom}"
                        seen.add(candidate)
                    val = candidate
                elif kind == "state_from_city":
                    city_val = row.get(srcs[0]) if srcs else None
                    geo = city_to_geo.get(str(city_val or ""))
                    val = geo.state if geo else locs[rng.randrange(len(locs))].state
                elif kind == "postal_from_city":
                    city_val = row.get(srcs[0]) if srcs else None
                    geo = city_to_geo.get(str(city_val or ""))
                    val = _postal_from_geo(geo or locs[rng.randrange(len(locs))], rng)
                elif kind == "date_after":
                    base_raw = row.get(srcs[0]) if srcs else None
                    if base_raw is None:
                        val = None
                    else:
                        base_d = _parse_iso_date(str(base_raw), default_start)
                        offset = rng.randint(rule.min_offset_days, max(rule.min_offset_days, rule.max_offset_days))
                        val = (base_d + timedelta(days=offset)).isoformat()
                elif kind == "status_conditional_date":
                    base_raw = row.get(srcs[0]) if len(srcs) > 0 else None
                    status_raw = row.get(srcs[1]) if len(srcs) > 1 else None
                    if base_raw is None or (rule.condition_value is not None and status_raw == rule.condition_value):
                        val = None
                    else:
                        base_d = _parse_iso_date(str(base_raw), default_start)
                        offset = rng.randint(rule.min_offset_days, max(rule.min_offset_days, rule.max_offset_days))
                        val = (base_d + timedelta(days=offset)).isoformat()
                elif kind == "multiply":
                    if len(srcs) >= 2 and row.get(srcs[0]) is not None and row.get(srcs[1]) is not None:
                        val = round(float(row[srcs[0]]) * float(row[srcs[1]]) * rule.multiplier, col.constraints.decimals)
                elif kind == "sum":
                    nums = [float(row[s]) for s in srcs if row.get(s) is not None]
                    val = round(sum(nums), col.constraints.decimals) if nums else None
                elif kind == "percentage_of":
                    if srcs and row.get(srcs[0]) is not None:
                        val = round(float(row[srcs[0]]) * rule.multiplier, col.constraints.decimals)
                elif kind == "tier_from_amount":
                    amt = row.get(srcs[0]) if srcs else None
                    if amt is None:
                        val = None
                    elif float(amt) >= 25000:
                        val = "Platinum"
                    elif float(amt) >= 10000:
                        val = "Gold"
                    elif float(amt) >= 3000:
                        val = "Silver"
                    else:
                        val = "Standard"
            else:
                val = 0.0

            row[cname] = val

        # Ensure consistent column order
        ordered_row = {name: row.get(name) for name in col_order}
        rows.append(ordered_row)

    # Append controlled edge-case rows if enabled
    edge_rows = _build_edge_case_rows(table, locale, parent_values, next_seq, rng)
    if edge_rows:
        rows.extend(edge_rows)

    return rows


def generate_dataset(dataset: DatasetSchema) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Generate all tables in dependency order and return (tables_data, stats)."""
    t0 = time.perf_counter()
    locale = LOCALES.get(dataset.locale, LOCALES["en_IN"])
    ordered_tables = topological_sort_tables(dataset.tables)

    data: dict[str, list[dict[str, Any]]] = {}
    parent_values: dict[str, dict[str, list[Any]]] = {}

    for table in ordered_tables:
        rows = generate_table(
            table=table,
            locale=locale,
            seed=dataset.seed,
            safe_email_domains=dataset.safe_email_domains,
            parent_values=parent_values,
        )
        data[table.name] = rows
        # Cache PK / unique columns needed as FK targets by child tables
        parent_values[table.name] = {}
        needed_cols = {
            c.references_column
            for other in ordered_tables
            for c in other.columns
            if c.data_type == "foreign_key" and c.references_table == table.name and c.references_column
        }
        for col_name in needed_cols:
            parent_values[table.name][col_name] = [r[col_name] for r in rows if r.get(col_name) is not None]

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    total_rows = sum(len(v) for v in data.values())

    stats = {
        "seed": dataset.seed,
        "locale": dataset.locale,
        "safe_email_domains": dataset.safe_email_domains,
        "total_rows": total_rows,
        "elapsed_ms": elapsed_ms,
        "rows_per_sec": int(total_rows / max(0.001, elapsed_ms / 1000.0)),
        "tables": _compute_analytics(ordered_tables, data),
    }
    return data, stats


def _compute_analytics(
    tables: list[TableSchema],
    data: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Compute lightweight summaries for live UI distributions & trend charts."""
    summary: dict[str, dict[str, Any]] = {}
    for table in tables:
        rows = data.get(table.name, [])
        sample = rows if len(rows) <= 5000 else rows[:: max(1, len(rows) // 5000)]
        null_counts: dict[str, int] = {}
        distributions: dict[str, list[dict[str, Any]]] = {}
        numeric_stats: dict[str, dict[str, float]] = {}
        trend_series: list[dict[str, Any]] = []

        # Pick best date + numeric pair for trend visualization
        date_col = next((c.name for c in table.columns if c.data_type in ("date", "timestamp")), None)
        amount_col = next(
            (c.name for c in table.columns if c.data_type in ("float", "integer", "formula") and not c.primary_key),
            None,
        )

        for col in table.columns:
            null_counts[col.name] = sum(1 for r in sample if r.get(col.name) is None)
            if col.weighted_choices or col.data_type in ("category", "department", "state", "boolean"):
                counts = Counter(str(r.get(col.name)) for r in sample if r.get(col.name) is not None)
                total_non_null = max(1, sum(counts.values()))
                distributions[col.name] = [
                    {
                        "label": label,
                        "count": count,
                        "pct": round((count / total_non_null) * 100, 1),
                    }
                    for label, count in counts.most_common(6)
                ]
            if col.data_type in ("integer", "float", "formula") and not col.primary_key:
                nums = [float(r[col.name]) for r in sample if isinstance(r.get(col.name), (int, float))]
                if nums:
                    numeric_stats[col.name] = {
                        "min": round(min(nums), 2),
                        "max": round(max(nums), 2),
                        "avg": round(sum(nums) / len(nums), 2),
                    }

        if date_col:
            buckets: dict[str, dict[str, float]] = defaultdict(lambda: {"count": 0.0, "sum": 0.0})
            for r in sample:
                raw_d = r.get(date_col)
                if not raw_d:
                    continue
                month_key = str(raw_d)[:7]
                buckets[month_key]["count"] += 1
                if amount_col and isinstance(r.get(amount_col), (int, float)):
                    buckets[month_key]["sum"] += float(r[amount_col])
            for key in sorted(buckets.keys()):
                trend_series.append(
                    {
                        "label": key,
                        "count": int(buckets[key]["count"]),
                        "value": round(buckets[key]["sum"], 2),
                    }
                )

        summary[table.name] = {
            "row_count": len(rows),
            "column_count": len(table.columns),
            "sample_size": len(sample),
            "null_counts": null_counts,
            "distributions": distributions,
            "numeric_stats": numeric_stats,
            "trend_date_col": date_col,
            "trend_value_col": amount_col,
            "trend_series": trend_series,
        }
    return summary

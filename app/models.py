"""Pydantic schemas defining datasets, tables, columns, rules, and API requests."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

DataType = Literal[
    "integer",
    "float",
    "string",
    "boolean",
    "timestamp",
    "date",
    "uuid",
    "email",
    "phone",
    "first_name",
    "last_name",
    "full_name",
    "company",
    "city",
    "state",
    "postal_code",
    "country",
    "address",
    "currency",
    "category",
    "sku",
    "url",
    "sentence",
    "product_name",
    "department",
    "job_title",
    "regex",
    "formula",
    "sequence",
    "foreign_key",
]

TrendType = Literal["flat", "upward", "downward", "seasonal", "spike"]
DistributionType = Literal["uniform", "normal", "pareto", "weighted"]
ExportFormat = Literal["csv", "json", "sql", "xlsx"]
SqlDialect = Literal["postgresql", "mysql", "sqlite"]
LocaleCode = Literal["en_IN", "en_US", "en_GB", "de_DE", "ja_JP"]


class WeightedChoice(BaseModel):
    value: Any
    weight: float = Field(..., gt=0, description="Relative positive weight")


class ColumnConstraints(BaseModel):
    min_value: float | None = None
    max_value: float | None = None
    decimals: int = Field(default=2, ge=0, le=6)
    min_length: int | None = Field(default=None, ge=1, le=500)
    max_length: int | None = Field(default=None, ge=1, le=500)
    regex_pattern: str | None = Field(default=None, max_length=200)
    date_start: str | None = None  # ISO date YYYY-MM-DD
    date_end: str | None = None    # ISO date YYYY-MM-DD
    prefix: str | None = None
    suffix: str | None = None
    step: int = Field(default=1, ge=1)
    start_at: int = Field(default=1)

    @model_validator(mode="after")
    def validate_ranges(self) -> "ColumnConstraints":
        if self.min_value is not None and self.max_value is not None and self.min_value > self.max_value:
            raise ValueError("min_value must be <= max_value")
        if self.min_length is not None and self.max_length is not None and self.min_length > self.max_length:
            raise ValueError("min_length must be <= max_length")
        return self


class CorrelationRule(BaseModel):
    """Links this column logically to another column in the same row."""

    kind: Literal[
        "email_from_names",
        "full_name_from_parts",
        "date_after",
        "state_from_city",
        "postal_from_city",
        "multiply",
        "sum",
        "percentage_of",
        "status_conditional_date",
        "tier_from_amount",
    ]
    source_columns: list[str] = Field(default_factory=list)
    min_offset_days: int = Field(default=1, ge=0, le=365)
    max_offset_days: int = Field(default=7, ge=0, le=365)
    multiplier: float = 1.0
    condition_value: Any = None  # e.g. only populate shipped_at when status != 'Cancelled'


class EdgeCaseConfig(BaseModel):
    inject_edge_cases: bool = False
    count: int = Field(default=0, ge=0, le=100)
    include_null_records: bool = True
    include_boundary_values: bool = True
    include_unicode_strings: bool = True
    include_long_strings: bool = False
    include_zero_and_negative: bool = False


class ColumnSchema(BaseModel):
    name: str
    data_type: DataType
    primary_key: bool = False
    unique: bool = False
    nullable: bool = False
    null_percentage: float = Field(default=0.0, ge=0.0, le=95.0)
    constraints: ColumnConstraints = Field(default_factory=ColumnConstraints)
    distribution: DistributionType = "uniform"
    weighted_choices: list[WeightedChoice] = Field(default_factory=list)
    trend: TrendType = "flat"
    trend_strength: float = Field(default=0.65, ge=0.0, le=1.0)
    references_table: str | None = None
    references_column: str | None = None
    correlation: CorrelationRule | None = None
    description: str = ""

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        clean = value.strip()
        if not IDENTIFIER_RE.match(clean):
            raise ValueError(f"Invalid column name '{value}'. Use letters, digits, and underscores.")
        return clean

    @model_validator(mode="after")
    def validate_fk(self) -> "ColumnSchema":
        if self.data_type == "foreign_key":
            if not self.references_table or not self.references_column:
                raise ValueError(f"Foreign key column '{self.name}' must define references_table and references_column.")
        if self.primary_key:
            self.nullable = False
            self.null_percentage = 0.0
        return self


class TableSchema(BaseModel):
    name: str
    row_count: int = Field(default=50, ge=1, le=250000)
    columns: list[ColumnSchema] = Field(..., min_length=1)
    edge_cases: EdgeCaseConfig = Field(default_factory=EdgeCaseConfig)
    description: str = ""

    @field_validator("name")
    @classmethod
    def validate_table_name(cls, value: str) -> str:
        clean = value.strip()
        if not IDENTIFIER_RE.match(clean):
            raise ValueError(f"Invalid table name '{value}'. Use letters, digits, and underscores.")
        return clean

    @model_validator(mode="after")
    def validate_unique_columns(self) -> "TableSchema":
        names = [c.name.lower() for c in self.columns]
        if len(names) != len(set(names)):
            raise ValueError(f"Table '{self.name}' contains duplicate column names.")
        return self


class DatasetSchema(BaseModel):
    name: str = Field(default="E-Commerce Demo", min_length=1, max_length=120)
    locale: LocaleCode = "en_IN"
    seed: int = Field(default=42, ge=0, le=2147483647)
    tables: list[TableSchema] = Field(..., min_length=1)
    safe_email_domains: bool = Field(
        default=True,
        description="Restrict generated emails strictly to non-routable RFC 2606 .example/.test domains (zero PII leakage).",
    )

    @model_validator(mode="after")
    def validate_tables(self) -> "DatasetSchema":
        table_map = {t.name: {c.name for c in t.columns} for t in self.tables}
        if len(table_map) != len(self.tables):
            raise ValueError("Duplicate table names found in schema.")
        for table in self.tables:
            for col in table.columns:
                if col.data_type == "foreign_key":
                    ref_table = col.references_table or ""
                    ref_col = col.references_column or ""
                    if ref_table not in table_map:
                        raise ValueError(
                            f"Column '{table.name}.{col.name}' references unknown table '{ref_table}'."
                        )
                    if ref_col not in table_map[ref_table]:
                        raise ValueError(
                            f"Column '{table.name}.{col.name}' references unknown column '{ref_table}.{ref_col}'."
                        )
                    if ref_table == table.name:
                        raise ValueError(f"Self-referencing foreign key '{table.name}.{col.name}' is not supported.")
        return self


class GenerateRequest(BaseModel):
    dataset: DatasetSchema
    preview_limit: int = Field(default=50, ge=1, le=500)


class ExportRequest(BaseModel):
    dataset: DatasetSchema
    format: ExportFormat = "csv"
    table_name: str | None = None
    sql_dialect: SqlDialect = "postgresql"
    include_create_table: bool = True
    batch_size: int = Field(default=100, ge=1, le=1000)


class SeedDatabaseRequest(BaseModel):
    dataset: DatasetSchema
    target: Literal["builtin_sqlite", "external"] = "builtin_sqlite"
    external_url: str | None = None
    drop_existing: bool = True


class SimulationConfig(BaseModel):
    latency_ms: int = Field(default=0, ge=0, le=5000)
    error_rate: float = Field(default=0.0, ge=0.0, le=1.0)

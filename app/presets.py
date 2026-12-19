"""Built-in multi-table relational schema presets for instant demos."""

from __future__ import annotations

from app.models import (
    ColumnConstraints,
    ColumnSchema,
    CorrelationRule,
    DatasetSchema,
    EdgeCaseConfig,
    TableSchema,
    WeightedChoice,
)


def get_presets() -> dict[str, DatasetSchema]:
    """Return curated relational dataset presets ready for one-click generation."""
    ecommerce = DatasetSchema(
        name="E-Commerce Storefront Demo",
        locale="en_IN",
        seed=42,
        safe_email_domains=True,
        tables=[
            TableSchema(
                name="customers",
                row_count=50,
                description="Parent customer directory with correlated names, emails, cities, states, and PIN codes.",
                columns=[
                    ColumnSchema(
                        name="customer_id",
                        data_type="uuid",
                        primary_key=True,
                        unique=True,
                        description="Unique customer identifier (UUID v4-style deterministic).",
                    ),
                    ColumnSchema(name="first_name", data_type="first_name"),
                    ColumnSchema(name="last_name", data_type="last_name"),
                    ColumnSchema(
                        name="full_name",
                        data_type="full_name",
                        correlation=CorrelationRule(
                            kind="full_name_from_parts",
                            source_columns=["first_name", "last_name"],
                        ),
                    ),
                    ColumnSchema(
                        name="email",
                        data_type="email",
                        unique=True,
                        correlation=CorrelationRule(
                            kind="email_from_names",
                            source_columns=["first_name", "last_name"],
                        ),
                    ),
                    ColumnSchema(name="phone", data_type="phone"),
                    ColumnSchema(name="city", data_type="city"),
                    ColumnSchema(
                        name="state",
                        data_type="state",
                        correlation=CorrelationRule(kind="state_from_city", source_columns=["city"]),
                    ),
                    ColumnSchema(
                        name="postal_code",
                        data_type="postal_code",
                        correlation=CorrelationRule(kind="postal_from_city", source_columns=["city"]),
                    ),
                    ColumnSchema(
                        name="segment",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="Retail", weight=60),
                            WeightedChoice(value="Prime", weight=28),
                            WeightedChoice(value="Enterprise", weight=12),
                        ],
                        distribution="weighted",
                    ),
                    ColumnSchema(
                        name="signup_date",
                        data_type="date",
                        constraints=ColumnConstraints(date_start="2025-01-01", date_end="2026-12-01"),
                        trend="upward",
                        trend_strength=0.65,
                    ),
                    ColumnSchema(
                        name="is_active",
                        data_type="boolean",
                        weighted_choices=[
                            WeightedChoice(value=True, weight=88),
                            WeightedChoice(value=False, weight=12),
                        ],
                        distribution="weighted",
                    ),
                ],
                edge_cases=EdgeCaseConfig(inject_edge_cases=False, count=2),
            ),
            TableSchema(
                name="products",
                row_count=20,
                description="Product catalog with realistic SKUs, categories, pricing, and inventory.",
                columns=[
                    ColumnSchema(
                        name="product_id",
                        data_type="sequence",
                        primary_key=True,
                        unique=True,
                        constraints=ColumnConstraints(start_at=1001, step=1),
                    ),
                    ColumnSchema(
                        name="sku",
                        data_type="regex",
                        unique=True,
                        constraints=ColumnConstraints(regex_pattern=r"SKU-[A-Z]{3}-[0-9]{4}"),
                    ),
                    ColumnSchema(name="product_name", data_type="product_name"),
                    ColumnSchema(name="category", data_type="category"),
                    ColumnSchema(
                        name="unit_price",
                        data_type="float",
                        constraints=ColumnConstraints(min_value=499, max_value=18999, decimals=2),
                        distribution="normal",
                    ),
                    ColumnSchema(
                        name="stock_qty",
                        data_type="integer",
                        constraints=ColumnConstraints(min_value=0, max_value=500),
                        distribution="uniform",
                    ),
                    ColumnSchema(
                        name="in_stock",
                        data_type="boolean",
                        weighted_choices=[
                            WeightedChoice(value=True, weight=92),
                            WeightedChoice(value=False, weight=8),
                        ],
                        distribution="weighted",
                    ),
                ],
            ),
            TableSchema(
                name="orders",
                row_count=200,
                description="Sales orders showing upward growth trends, weighted statuses, and valid ship_date > order_date.",
                columns=[
                    ColumnSchema(
                        name="order_id",
                        data_type="sequence",
                        primary_key=True,
                        unique=True,
                        constraints=ColumnConstraints(start_at=50001, step=1),
                    ),
                    ColumnSchema(
                        name="order_code",
                        data_type="regex",
                        unique=True,
                        constraints=ColumnConstraints(regex_pattern=r"ORD-2026-[0-9]{5}"),
                    ),
                    ColumnSchema(
                        name="customer_id",
                        data_type="foreign_key",
                        references_table="customers",
                        references_column="customer_id",
                        distribution="pareto",
                    ),
                    ColumnSchema(
                        name="order_date",
                        data_type="date",
                        constraints=ColumnConstraints(date_start="2026-01-01", date_end="2026-12-15"),
                        trend="upward",
                        trend_strength=0.75,
                    ),
                    ColumnSchema(
                        name="status",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="Completed", weight=70),
                            WeightedChoice(value="Pending", weight=20),
                            WeightedChoice(value="Cancelled", weight=10),
                        ],
                        distribution="weighted",
                    ),
                    ColumnSchema(
                        name="ship_date",
                        data_type="date",
                        nullable=True,
                        correlation=CorrelationRule(
                            kind="status_conditional_date",
                            source_columns=["order_date", "status"],
                            min_offset_days=1,
                            max_offset_days=5,
                            condition_value="Cancelled",
                        ),
                    ),
                    ColumnSchema(
                        name="payment_method",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="UPI", weight=48),
                            WeightedChoice(value="Card", weight=30),
                            WeightedChoice(value="NetBanking", weight=14),
                            WeightedChoice(value="COD", weight=8),
                        ],
                        distribution="weighted",
                    ),
                    ColumnSchema(name="currency", data_type="currency"),
                    ColumnSchema(
                        name="order_total",
                        data_type="float",
                        constraints=ColumnConstraints(min_value=799, max_value=45000, decimals=2),
                        trend="upward",
                        trend_strength=0.7,
                        distribution="normal",
                    ),
                    ColumnSchema(
                        name="notes",
                        data_type="sentence",
                        nullable=True,
                        null_percentage=45.0,
                    ),
                ],
            ),
            TableSchema(
                name="order_items",
                row_count=450,
                description="Child line items linked to both orders and products with computed line_total.",
                columns=[
                    ColumnSchema(
                        name="item_id",
                        data_type="sequence",
                        primary_key=True,
                        unique=True,
                        constraints=ColumnConstraints(start_at=1, step=1),
                    ),
                    ColumnSchema(
                        name="order_id",
                        data_type="foreign_key",
                        references_table="orders",
                        references_column="order_id",
                    ),
                    ColumnSchema(
                        name="product_id",
                        data_type="foreign_key",
                        references_table="products",
                        references_column="product_id",
                    ),
                    ColumnSchema(
                        name="quantity",
                        data_type="integer",
                        constraints=ColumnConstraints(min_value=1, max_value=6),
                        weighted_choices=[
                            WeightedChoice(value=1, weight=48),
                            WeightedChoice(value=2, weight=28),
                            WeightedChoice(value=3, weight=12),
                            WeightedChoice(value=4, weight=7),
                            WeightedChoice(value=5, weight=5),
                        ],
                        distribution="weighted",
                    ),
                    ColumnSchema(
                        name="unit_price",
                        data_type="float",
                        constraints=ColumnConstraints(min_value=499, max_value=14999, decimals=2),
                        distribution="normal",
                    ),
                    ColumnSchema(
                        name="line_total",
                        data_type="formula",
                        correlation=CorrelationRule(
                            kind="multiply",
                            source_columns=["quantity", "unit_price"],
                        ),
                        constraints=ColumnConstraints(decimals=2),
                    ),
                ],
            ),
        ],
    )

    saas = DatasetSchema(
        name="B2B SaaS Growth Dashboard",
        locale="en_US",
        seed=108,
        safe_email_domains=True,
        tables=[
            TableSchema(
                name="accounts",
                row_count=60,
                description="Enterprise and SMB customer workspaces with plan tiers and MRR.",
                columns=[
                    ColumnSchema(name="account_id", data_type="uuid", primary_key=True, unique=True),
                    ColumnSchema(name="company_name", data_type="company"),
                    ColumnSchema(name="city", data_type="city"),
                    ColumnSchema(
                        name="state",
                        data_type="state",
                        correlation=CorrelationRule(kind="state_from_city", source_columns=["city"]),
                    ),
                    ColumnSchema(
                        name="plan_tier",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="Starter", weight=50),
                            WeightedChoice(value="Growth", weight=35),
                            WeightedChoice(value="Enterprise", weight=15),
                        ],
                        distribution="weighted",
                    ),
                    ColumnSchema(
                        name="mrr_usd",
                        data_type="float",
                        constraints=ColumnConstraints(min_value=49, max_value=4500, decimals=2),
                        trend="upward",
                        trend_strength=0.82,
                    ),
                    ColumnSchema(
                        name="created_at",
                        data_type="date",
                        constraints=ColumnConstraints(date_start="2025-01-01", date_end="2026-12-01"),
                        trend="upward",
                        trend_strength=0.75,
                    ),
                ],
            ),
            TableSchema(
                name="users",
                row_count=220,
                description="Workspace users linked to accounts with correlated emails and roles.",
                columns=[
                    ColumnSchema(name="user_id", data_type="uuid", primary_key=True, unique=True),
                    ColumnSchema(
                        name="account_id",
                        data_type="foreign_key",
                        references_table="accounts",
                        references_column="account_id",
                    ),
                    ColumnSchema(name="first_name", data_type="first_name"),
                    ColumnSchema(name="last_name", data_type="last_name"),
                    ColumnSchema(
                        name="email",
                        data_type="email",
                        unique=True,
                        correlation=CorrelationRule(
                            kind="email_from_names",
                            source_columns=["first_name", "last_name"],
                        ),
                    ),
                    ColumnSchema(name="department", data_type="department"),
                    ColumnSchema(name="job_title", data_type="job_title"),
                    ColumnSchema(
                        name="role",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="Member", weight=72),
                            WeightedChoice(value="Admin", weight=20),
                            WeightedChoice(value="Owner", weight=8),
                        ],
                        distribution="weighted",
                    ),
                ],
            ),
            TableSchema(
                name="subscriptions",
                row_count=180,
                description="Monthly billing events with churn/renewal status distributions.",
                columns=[
                    ColumnSchema(
                        name="subscription_id",
                        data_type="sequence",
                        primary_key=True,
                        unique=True,
                        constraints=ColumnConstraints(start_at=9000, step=1),
                    ),
                    ColumnSchema(
                        name="account_id",
                        data_type="foreign_key",
                        references_table="accounts",
                        references_column="account_id",
                    ),
                    ColumnSchema(
                        name="billing_date",
                        data_type="date",
                        constraints=ColumnConstraints(date_start="2026-01-01", date_end="2026-12-15"),
                        trend="upward",
                        trend_strength=0.7,
                    ),
                    ColumnSchema(
                        name="amount_usd",
                        data_type="float",
                        constraints=ColumnConstraints(min_value=49, max_value=9500, decimals=2),
                        trend="upward",
                        trend_strength=0.8,
                    ),
                    ColumnSchema(
                        name="tax_usd",
                        data_type="formula",
                        correlation=CorrelationRule(
                            kind="percentage_of",
                            source_columns=["amount_usd"],
                            multiplier=0.08,
                        ),
                        constraints=ColumnConstraints(decimals=2),
                    ),
                    ColumnSchema(
                        name="invoice_status",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="Paid", weight=82),
                            WeightedChoice(value="Open", weight=12),
                            WeightedChoice(value="Past Due", weight=6),
                        ],
                        distribution="weighted",
                    ),
                ],
            ),
        ],
    )

    fintech = DatasetSchema(
        name="FinTech Payments & Risk Demo",
        locale="en_GB",
        seed=2026,
        safe_email_domains=True,
        tables=[
            TableSchema(
                name="merchants",
                row_count=40,
                description="Registered merchant entities with compliance codes and risk tiers.",
                columns=[
                    ColumnSchema(
                        name="merchant_id",
                        data_type="regex",
                        primary_key=True,
                        unique=True,
                        constraints=ColumnConstraints(regex_pattern=r"MRC-[A-Z0-9]{6}"),
                    ),
                    ColumnSchema(name="business_name", data_type="company"),
                    ColumnSchema(name="city", data_type="city"),
                    ColumnSchema(
                        name="risk_tier",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="Low", weight=74),
                            WeightedChoice(value="Medium", weight=20),
                            WeightedChoice(value="High", weight=6),
                        ],
                        distribution="weighted",
                    ),
                    ColumnSchema(name="onboarded_date", data_type="date"),
                ],
            ),
            TableSchema(
                name="transactions",
                row_count=300,
                description="Payment transactions with seasonal spike trends and fraud flags.",
                columns=[
                    ColumnSchema(name="txn_id", data_type="uuid", primary_key=True, unique=True),
                    ColumnSchema(
                        name="merchant_id",
                        data_type="foreign_key",
                        references_table="merchants",
                        references_column="merchant_id",
                    ),
                    ColumnSchema(
                        name="created_at",
                        data_type="timestamp",
                        constraints=ColumnConstraints(date_start="2026-01-01", date_end="2026-12-18"),
                        trend="seasonal",
                        trend_strength=0.75,
                    ),
                    ColumnSchema(
                        name="amount",
                        data_type="float",
                        constraints=ColumnConstraints(min_value=5.0, max_value=2400.0, decimals=2),
                        distribution="normal",
                    ),
                    ColumnSchema(name="currency", data_type="currency"),
                    ColumnSchema(
                        name="status",
                        data_type="string",
                        weighted_choices=[
                            WeightedChoice(value="Settled", weight=76),
                            WeightedChoice(value="Authorized", weight=14),
                            WeightedChoice(value="Declined", weight=7),
                            WeightedChoice(value="Chargeback", weight=3),
                        ],
                        distribution="weighted",
                    ),
                    ColumnSchema(
                        name="risk_score",
                        data_type="integer",
                        constraints=ColumnConstraints(min_value=1, max_value=100),
                        distribution="pareto",
                    ),
                ],
                edge_cases=EdgeCaseConfig(
                    inject_edge_cases=True,
                    count=4,
                    include_zero_and_negative=True,
                    include_boundary_values=True,
                ),
            ),
        ],
    )

    return {
        "ecommerce": ecommerce,
        "saas": saas,
        "fintech": fintech,
    }

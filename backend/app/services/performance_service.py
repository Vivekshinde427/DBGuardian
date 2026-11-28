"""
SQL Performance Analyzer Service.
Provides:
1. Safe EXPLAIN and EXPLAIN ANALYZE for read-only SELECT queries.
2. Automated Index Experiment: measures actual execution plans before and after an index.
3. Lab sample data seeder: creates populated benchmark tables for performance testing.
"""

import json
import re
from typing import Any, Dict, List, Tuple
from sqlalchemy import create_engine, text

from app.models.database_instance import DatabaseInstance
from app.services.workbench_service import validate_read_only_sql, SQLValidationError
from app.schemas.performance import (
    ExplainRequest,
    ExplainResponse,
    IndexExperimentRequest,
    IndexExperimentResponse,
    IndexExperimentResult,
    SeedDataResponse,
)

STATEMENT_TIMEOUT_MS = 10000


def _build_dsn(instance: DatabaseInstance, password: str = "") -> str:
    return (
        f"postgresql+psycopg://{instance.db_user}:{password}"
        f"@{instance.host}:{instance.port}/{instance.db_name}"
    )


def _extract_plan_metrics(node: Dict[str, Any], scan_types: List[str]) -> None:
    node_type = node.get("Node Type", "")
    if node_type:
        scan_types.append(node_type)
    for child in node.get("Plans", []):
        _extract_plan_metrics(child, scan_types)


def explain_query(instance: DatabaseInstance, request: ExplainRequest, password: str = "") -> ExplainResponse:
    """Execute EXPLAIN or safe EXPLAIN ANALYZE against the lab database."""
    if "app" in instance.db_name.lower():
        raise SQLValidationError("Performance Analyzer cannot be run against the application database.")

    sanitized_sql = validate_read_only_sql(request.sql)

    explain_prefix = (
        "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "
        if request.analyze
        else "EXPLAIN (FORMAT JSON) "
    )
    explain_sql = f"{explain_prefix}{sanitized_sql}"

    dsn = _build_dsn(instance, password)
    engine = create_engine(
        dsn,
        pool_pre_ping=False,
        connect_args={
            "connect_timeout": 5,
            "options": f"-c default_transaction_read_only=on -c statement_timeout={STATEMENT_TIMEOUT_MS}",
        },
    )

    try:
        with engine.connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            result = conn.execute(text(explain_sql))
            raw_data = result.scalar()
        engine.dispose()
    except Exception as exc:
        raise SQLValidationError(f"EXPLAIN execution failed: {str(exc)}")

    # Parse JSON plan returned by PostgreSQL
    if isinstance(raw_data, str):
        parsed_plan = json.loads(raw_data)
    else:
        parsed_plan = raw_data

    plan_root = parsed_plan[0].get("Plan", {}) if parsed_plan else {}
    total_cost = plan_root.get("Total Cost")
    execution_time = parsed_plan[0].get("Execution Time")
    planning_time = parsed_plan[0].get("Planning Time")

    scan_types: List[str] = []
    _extract_plan_metrics(plan_root, scan_types)

    has_seq_scan = "Seq Scan" in scan_types
    recommendations: List[str] = []

    if has_seq_scan:
        recommendations.append(
            "Sequential Scan detected. If this table contains thousands of rows, adding a B-Tree index on the filtered column can replace the full table scan with an Index Scan."
        )
    if execution_time and execution_time > 50.0:
        recommendations.append(
            f"Execution time ({execution_time:.2f} ms) is elevated for a single query. Check join algorithms and buffer hits."
        )
    if not recommendations:
        recommendations.append("Query plan is efficient; index or index-only scan utilized.")

    summary = (
        f"Plan: {plan_root.get('Node Type', 'Query')} | Cost: {total_cost} | "
        + (f"Execution: {execution_time:.2f} ms" if execution_time is not None else "Estimated only")
    )

    return ExplainResponse(
        plan_format="json",
        raw_plan=parsed_plan if isinstance(parsed_plan, list) else [parsed_plan],
        summary=summary,
        total_cost=total_cost,
        execution_time_ms=execution_time,
        planning_time_ms=planning_time,
        scan_types=scan_types,
        has_seq_scan=has_seq_scan,
        recommendations=recommendations,
    )


def run_index_experiment(
    instance: DatabaseInstance,
    request: IndexExperimentRequest,
    password: str = "",
) -> IndexExperimentResponse:
    """
    Automated Before/After Index Experiment:
    1. Runs EXPLAIN ANALYZE on query without index.
    2. Builds an index on specified table(column).
    3. Runs EXPLAIN ANALYZE on query with index.
    4. Computes measured speedup and cleans up the temporary test index.
    """
    if "app" in instance.db_name.lower():
        raise SQLValidationError("Experiments cannot be run against the application database.")

    # Validate table and column names to prevent SQL injection
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", request.table_name):
        raise SQLValidationError("Invalid table name.")
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", request.column_name):
        raise SQLValidationError("Invalid column name.")

    sanitized_query = validate_read_only_sql(request.query_sql)
    idx_name = f"idx_exp_{request.table_name}_{request.column_name}"

    dsn = _build_dsn(instance, password)
    engine = create_engine(dsn, connect_args={"connect_timeout": 5})

    try:
        with engine.connect() as conn:
            # Step 1: Baseline EXPLAIN ANALYZE (before index)
            conn.execute(text(f"DROP INDEX IF EXISTS {idx_name};"))
            before_res = conn.execute(text(f"EXPLAIN (ANALYZE, FORMAT JSON) {sanitized_query}")).scalar()
            before_plan = json.loads(before_res)[0] if isinstance(before_res, str) else before_res[0]

            before_node = before_plan.get("Plan", {})
            before_scans: List[str] = []
            _extract_plan_metrics(before_node, before_scans)
            before_time = float(before_plan.get("Execution Time", 0.0))
            before_cost = float(before_node.get("Total Cost", 0.0))

            # Step 2: Create Index
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {request.table_name}({request.column_name});"))
            conn.execute(text(f"ANALYZE {request.table_name};"))

            # Step 3: Post-Index EXPLAIN ANALYZE
            after_res = conn.execute(text(f"EXPLAIN (ANALYZE, FORMAT JSON) {sanitized_query}")).scalar()
            after_plan = json.loads(after_res)[0] if isinstance(after_res, str) else after_res[0]

            after_node = after_plan.get("Plan", {})
            after_scans: List[str] = []
            _extract_plan_metrics(after_node, after_scans)
            after_time = float(after_plan.get("Execution Time", 0.0))
            after_cost = float(after_node.get("Total Cost", 0.0))

            # Step 4: Cleanup
            conn.execute(text(f"DROP INDEX IF EXISTS {idx_name};"))
        engine.dispose()
    except Exception as exc:
        raise SQLValidationError(f"Index experiment failed: {str(exc)}")

    speedup = round(before_time / after_time, 2) if after_time > 0 else None

    recommendation = (
        f"Index on '{request.table_name}.{request.column_name}' switched scan from {before_scans[0] if before_scans else 'Seq Scan'} "
        f"to {after_scans[0] if after_scans else 'Index Scan'}, reducing execution time from {before_time:.2f} ms to {after_time:.2f} ms."
        if speedup and speedup > 1.0
        else "No significant improvement observed; query planner may prefer full scan for small cardinality or table size."
    )

    tradeoffs_note = (
        "Engineering Trade-Off: Secondary B-Tree indexes speed up SELECT lookups and range scans, "
        "but introduce overhead: each INSERT/UPDATE/DELETE must write both table heap and index pages, "
        "and indexes consume RAM (buffer cache) and disk storage."
    )

    return IndexExperimentResponse(
        table_name=request.table_name,
        column_name=request.column_name,
        before_index=IndexExperimentResult(
            scan_type=before_scans[0] if before_scans else "Seq Scan",
            execution_time_ms=before_time,
            total_cost=before_cost,
            plan_summary=f"{before_node.get('Node Type')} (Cost: {before_cost})",
        ),
        after_index=IndexExperimentResult(
            scan_type=after_scans[0] if after_scans else "Index Scan",
            execution_time_ms=after_time,
            total_cost=after_cost,
            plan_summary=f"{after_node.get('Node Type')} (Cost: {after_cost})",
        ),
        speedup_factor=speedup,
        recommendation=recommendation,
        tradeoffs_note=tradeoffs_note,
    )


def seed_sample_lab_data(instance: DatabaseInstance, row_count: int = 10000, password: str = "") -> SeedDataResponse:
    """Create and seed lab benchmark tables with sample rows for query and index testing."""
    if "app" in instance.db_name.lower():
        raise SQLValidationError("Cannot seed benchmark data into the application database.")

    dsn = _build_dsn(instance, password)
    engine = create_engine(dsn, connect_args={"connect_timeout": 5})

    create_table_ddl = """
        CREATE TABLE IF NOT EXISTS lab_customers (
            id SERIAL PRIMARY KEY,
            account_number VARCHAR(32) NOT NULL,
            full_name VARCHAR(128) NOT NULL,
            email VARCHAR(255) NOT NULL,
            country_code VARCHAR(3) NOT NULL,
            balance NUMERIC(12, 2) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT NOW()
        );
    """

    seed_insert_sql = text(f"""
        INSERT INTO lab_customers (account_number, full_name, email, country_code, balance, is_active, created_at)
        SELECT 
            'ACC-' || lpad(i::text, 8, '0'),
            'Customer ' || i,
            'customer_' || i || '@example-lab.local',
            CASE (i % 5)
                WHEN 0 THEN 'USA'
                WHEN 1 THEN 'GBR'
                WHEN 2 THEN 'DEU'
                WHEN 3 THEN 'IND'
                ELSE 'CAN'
            END,
            round((random() * 50000)::numeric, 2),
            (i % 10 != 0),
            NOW() - (i || ' minutes')::interval
        FROM generate_series(1, {row_count}) AS i;
    """)

    try:
        with engine.connect() as conn:
            conn.execute(text(create_table_ddl))
            conn.execute(text("TRUNCATE TABLE lab_customers;"))
            conn.execute(seed_insert_sql)
            conn.execute(text("ANALYZE lab_customers;"))
            count = conn.execute(text("SELECT count(*) FROM lab_customers;")).scalar()
        engine.dispose()
    except Exception as exc:
        raise SQLValidationError(f"Failed to seed lab data: {str(exc)}")

    return SeedDataResponse(
        table_name="lab_customers",
        rows_inserted=int(count),
        status="success",
        message=f"Successfully populated lab_customers table with {count:,} sample rows for benchmarking.",
    )

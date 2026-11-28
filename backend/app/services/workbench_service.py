"""
SQL Workbench Service: Strict read-only query execution against the dedicated lab database.
Enforces defense-in-depth:
1. Multi-statement prevention (rejects semicolon-separated queries)
2. Grammar and keyword validation (SELECT / WITH ... SELECT only; forbids DDL, DML, administrative commands)
3. Target database constraint (must be a lab database)
4. Read-only transaction and statement timeout enforcement
5. Row limit enforcement
6. Comprehensive query audit history recording
"""

import re
import time
from typing import List, Tuple, Any, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models.database_instance import DatabaseInstance
from app.models.query_history import QueryHistory
from app.schemas.workbench import (
    QueryExecuteRequest,
    QueryExecuteResponse,
    TableInfo,
    TableColumnInfo,
)

# Prohibited SQL keywords anywhere in statement or clauses
FORBIDDEN_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE",
    "GRANT", "REVOKE", "COPY", "EXECUTE", "SET", "RESET", "VACUUM",
    "REINDEX", "LOCK", "CALL", "DO", "BEGIN", "COMMIT", "ROLLBACK",
    "SAVEPOINT", "MERGE", "RENAME", "REFRESH", "DISCARD", "LOAD",
}

STATEMENT_TIMEOUT_MS = 5000
MAX_ROW_LIMIT = 1000


class SQLValidationError(Exception):
    """Raised when an SQL statement fails security validation."""
    pass


def validate_read_only_sql(sql: str) -> str:
    """
    Validate that the SQL query is a single, safe, read-only SELECT statement.
    Returns cleaned SQL without trailing semicolon.
    """
    cleaned = sql.strip()
    if not cleaned:
        raise SQLValidationError("Query cannot be empty.")

    # 1. Remove comments (-- comment and /* comment */) for validation
    no_comments = re.sub(r"--[^\n]*", "", cleaned)
    no_comments = re.sub(r"/\*.*?\*/", "", no_comments, flags=re.DOTALL).strip()

    if not no_comments:
        raise SQLValidationError("Query contains only comments.")

    # 2. Check for multi-statements: reject any semicolons that are not just a single trailing semicolon
    if ";" in no_comments:
        parts = [p.strip() for p in no_comments.split(";") if p.strip()]
        if len(parts) > 1:
            raise SQLValidationError(
                "Multi-statement queries are strictly forbidden. Only a single SELECT statement is permitted."
            )
        no_comments = parts[0]

    # Cleaned statement without trailing semicolon
    stmt = no_comments.rstrip(";").strip()

    # 3. Must start with SELECT or WITH
    first_token_match = re.match(r"^([a-zA-Z]+)", stmt)
    if not first_token_match:
        raise SQLValidationError("Invalid SQL syntax.")

    first_keyword = first_token_match.group(1).upper()
    if first_keyword not in ("SELECT", "WITH"):
        raise SQLValidationError(
            f"Only SELECT queries are allowed in the SQL Workbench. Statement started with '{first_keyword}'."
        )

    # 4. Tokenize and check against forbidden keywords
    tokens = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", stmt)
    upper_tokens = {t.upper() for t in tokens}

    # If starts with WITH, verify it eventually has a SELECT and no forbidden tokens
    if first_keyword == "WITH" and "SELECT" not in upper_tokens:
        raise SQLValidationError("Common Table Expressions (WITH) must culminate in a SELECT statement.")

    forbidden_found = upper_tokens.intersection(FORBIDDEN_KEYWORDS)
    if forbidden_found:
        raise SQLValidationError(
            f"Statement contains prohibited operation or keyword: {', '.join(sorted(forbidden_found))}."
        )

    return stmt


def _build_lab_dsn(instance: DatabaseInstance, password: str = "") -> str:
    """Build PostgreSQL DSN with psycopg driver."""
    return (
        f"postgresql+psycopg://{instance.db_user}:{password}"
        f"@{instance.host}:{instance.port}/{instance.db_name}"
    )


def execute_workbench_query(
    db: Session,
    instance: DatabaseInstance,
    request: QueryExecuteRequest,
    user_id: Optional[int] = None,
    password: str = "",
) -> QueryExecuteResponse:
    """
    Executes a read-only query against the lab database under strict safety controls.
    Records outcome in query history.
    """
    # Safety Check: Target database validation
    if "app" in instance.db_name.lower():
        raise SQLValidationError(
            "SQL Workbench cannot be executed against the application database. Select a dedicated lab instance."
        )

    # Validate SQL
    sanitized_sql = validate_read_only_sql(request.sql)
    row_limit = min(request.row_limit or 100, MAX_ROW_LIMIT)

    start_time = time.monotonic()
    status = "error"
    error_message: Optional[str] = None
    columns: List[str] = []
    rows: List[List[Any]] = []
    row_count = 0
    truncated = False

    try:
        dsn = _build_lab_dsn(instance, password)
        # Connect with statement timeout in connect_args or session init
        engine = create_engine(
            dsn,
            pool_pre_ping=False,
            connect_args={
                "connect_timeout": 5,
                "options": f"-c default_transaction_read_only=on -c statement_timeout={STATEMENT_TIMEOUT_MS}",
            },
        )

        with engine.connect() as conn:
            # Enforce read-only transaction explicitly
            conn.execute(text("SET TRANSACTION READ ONLY"))
            result = conn.execute(text(sanitized_sql))

            if result.returns_rows:
                columns = list(result.keys())
                # Fetch up to row_limit + 1 to detect truncation
                fetched = result.fetchmany(row_limit + 1)
                if len(fetched) > row_limit:
                    truncated = True
                    fetched = fetched[:row_limit]

                # Convert row values to serializable types
                rows = [
                    [str(val) if isinstance(val, (bytes, bytearray)) else val for val in row]
                    for row in fetched
                ]
                row_count = len(rows)

        engine.dispose()
        status = "success"

    except Exception as exc:
        error_message = str(exc)[:1000]
    finally:
        duration_ms = round((time.monotonic() - start_time) * 1000, 2)

        # Record query history
        history_entry = QueryHistory(
            user_id=user_id,
            instance_id=instance.id,
            query_text=sanitized_sql,
            status=status,
            duration_ms=duration_ms,
            row_count=row_count if status == "success" else None,
            error_message=error_message,
        )
        db.add(history_entry)
        db.commit()

    if status == "error":
        raise SQLValidationError(f"Execution failed: {error_message}")

    return QueryExecuteResponse(
        columns=columns,
        rows=rows,
        row_count=row_count,
        duration_ms=duration_ms,
        truncated=truncated,
        message=f"Returned {row_count} rows in {duration_ms} ms." + (" (Truncated to limit)" if truncated else ""),
    )


def get_lab_schema(instance: DatabaseInstance, password: str = "") -> List[TableInfo]:
    """Inspect tables and columns in the lab database for the query editor."""
    dsn = _build_lab_dsn(instance, password)
    engine = create_engine(dsn, connect_args={"connect_timeout": 5})

    schema_query = text("""
        SELECT table_name, column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position;
    """)

    tables_map = {}
    try:
        with engine.connect() as conn:
            results = conn.execute(schema_query).fetchall()
            for row in results:
                t_name, c_name, d_type, is_null = row[0], row[1], row[2], row[3] == "YES"
                if t_name not in tables_map:
                    tables_map[t_name] = []
                tables_map[t_name].append(
                    TableColumnInfo(
                        column_name=c_name,
                        data_type=d_type,
                        is_nullable=is_null,
                    )
                )
        engine.dispose()
    except Exception:
        # If schema introspection fails (e.g. offline lab), return empty list gracefully
        return []

    return [
        TableInfo(table_name=t_name, columns=cols)
        for t_name, cols in tables_map.items()
    ]

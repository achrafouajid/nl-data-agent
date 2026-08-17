from typing import Tuple
import sqlglot
from sqlglot import exp

# Allowlist of allowed tables in structured schema
ALLOWED_TABLES = {
    "customers",
    "agents",
    "tickets",
    "ticket_messages",
    "ticket_assignments",
}

# Allowlist of allowed columns per table
ALLOWED_COLUMNS = {
    "customers": {"id", "name", "email", "plan_tier", "created_at"},
    "agents": {"id", "name", "team"},
    "tickets": {"id", "customer_id", "subject", "status", "priority", "created_at", "resolved_at"},
    "ticket_messages": {"id", "ticket_id", "author_role", "body", "created_at"},
    "ticket_assignments": {"ticket_id", "agent_id", "assigned_at"},
}

# Dangerous AST expression types that must never be executed
FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Grant,
    exp.Revoke,
    exp.Command,
)


class SQLValidator:
    """
    Validates model-generated SQL queries using sqlglot AST parsing.
    Enforces read-only SELECT semantics, table allowlists, and automatic LIMIT bounds.
    """

    @staticmethod
    def validate_and_sanitize(raw_sql: str) -> Tuple[bool, str]:
        if not raw_sql or not raw_sql.strip():
            return False, "Empty SQL query."

        cleaned_sql = raw_sql.strip()

        # Clean markdown code blocks if model wrapped query in ```sql ... ```
        if cleaned_sql.startswith("```"):
            lines = cleaned_sql.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            cleaned_sql = "\n".join(lines).strip()

        # Check multi-statement injection (semicolons separating queries)
        try:
            statements = sqlglot.parse(cleaned_sql, read="postgres")
        except Exception as e:
            return False, f"SQL Syntax Error: {str(e)}"

        # Filter out empty statements resulting from trailing semicolons
        valid_statements = [stmt for stmt in statements if stmt is not None]
        if len(valid_statements) != 1:
            return False, f"Forbidden: Multiple SQL statements detected ({len(valid_statements)} statements)."

        expression = valid_statements[0]

        # 1. Must be a SELECT query
        if not isinstance(expression, exp.Select):
            return False, f"Forbidden: Only single SELECT queries are permitted (got {expression.key.upper()})."

        # 2. Recheck forbidden AST nodes anywhere in tree
        for node in expression.walk():
            if isinstance(node, FORBIDDEN_EXPRESSIONS):
                return False, f"Forbidden: Operation {node.key.upper()} is strictly disallowed."

        # 3. Table allowlist check
        tables_found = set()
        for table in expression.find_all(exp.Table):
            table_name = table.name.lower()
            if table_name:
                tables_found.add(table_name)
                if table_name not in ALLOWED_TABLES:
                    return False, f"Forbidden: Query accesses unauthorized table '{table_name}'."

        if not tables_found:
            # Query like SELECT 1;
            pass

        # 4. Enforce or inject LIMIT 50
        limit_node = expression.find(exp.Limit)
        if limit_node:
            try:
                limit_val = int(limit_node.expression.this)
                if limit_val > 50:
                    # Cap at 50
                    limit_node.expression.replace(exp.Literal.number(50))
            except Exception:
                expression = expression.limit(50)
        else:
            expression = expression.limit(50)

        sanitized_sql = expression.sql(dialect="postgres")
        return True, sanitized_sql

"""Install the least-privilege employee lookup function in the demo database."""

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from helpdesk.mcp_tools.settings import MCPSettings

ROLE = "helpdesk_employee_reader"
RAG_ROLE = "helpdesk_policy_reader"

FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION public.read_leave_for_principal(
    p_caller text, p_target text, p_kind text
)
RETURNS TABLE(leave_type text, allocation numeric, used numeric,
              days_left numeric, as_of date)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
    SELECT l.leave_type, l.allocation, l.used,
           l.allocation - l.used, l.as_of
    FROM public.leave_balances l
    JOIN public.employees e ON e.employee_id = l.employee_id
    WHERE e.employee_id = p_target
      AND EXISTS (
        SELECT 1 FROM public.employees c WHERE c.employee_id = p_caller
      )
      AND (e.employee_id = p_caller OR e.manager_id = p_caller)
      AND (p_kind = 'all' OR l.leave_type = p_kind)
    ORDER BY l.leave_type;
$$;
"""


def setup(settings: MCPSettings) -> None:
    if not settings.database_url.get_secret_value():
        raise ValueError("DATABASE_URL is required for database bootstrap.")
    runtime = conninfo_to_dict(settings.mcp_database_url.get_secret_value())
    if runtime.get("user") != ROLE or not runtime.get("password"):
        raise ValueError("Use the dedicated helpdesk_employee_reader role with a local password")
    rag_runtime = conninfo_to_dict(settings.rag_database_url.get_secret_value())
    if rag_runtime.get("user") != RAG_ROLE or not rag_runtime.get("password"):
        raise ValueError("Use the dedicated helpdesk_policy_reader role with a local password")
    with psycopg.connect(settings.database_url.get_secret_value()) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,))
            if not cur.fetchone():
                cur.execute(
                    sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD {}")
                    .format(sql.Identifier(ROLE), sql.Literal(runtime["password"]))
                )
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (RAG_ROLE,))
            if not cur.fetchone():
                cur.execute(
                    sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD {}")
                    .format(sql.Identifier(RAG_ROLE), sql.Literal(rag_runtime["password"]))
                )
            cur.execute(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(sql.Identifier(RAG_ROLE)))
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(RAG_ROLE)))
            cur.execute(sql.SQL("GRANT SELECT ON public.policy_chunks TO {}").format(sql.Identifier(RAG_ROLE)))
            cur.execute(FUNCTION_SQL)
            cur.execute("REVOKE ALL ON FUNCTION public.read_leave_for_principal(text,text,text) FROM PUBLIC")
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(ROLE)))
            cur.execute(sql.SQL("GRANT EXECUTE ON FUNCTION public.read_leave_for_principal(text,text,text) TO {}").format(sql.Identifier(ROLE)))
            # Ensure the role never receives direct table access in this project.
            cur.execute(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(sql.Identifier(ROLE)))


if __name__ == "__main__":
    setup(MCPSettings())
    print("Employee lookup function and constrained employee/policy roles are ready.")

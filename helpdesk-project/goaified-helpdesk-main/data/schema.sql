CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE employees (
    emp_id      text PRIMARY KEY,
    full_name   text NOT NULL,
    work_email  text NOT NULL UNIQUE,
    department  text NOT NULL,
    title       text NOT NULL,
    manager_id  text REFERENCES employees(emp_id),
    office      text NOT NULL,
    joined_on   date NOT NULL
);

CREATE TABLE leave_balances (
    emp_id        text NOT NULL REFERENCES employees(emp_id),
    leave_type    text NOT NULL CHECK (leave_type IN ('annual', 'casual', 'sick')),
    entitled_days numeric(5,1) NOT NULL,
    used_days     numeric(5,1) NOT NULL,
    as_of         date NOT NULL,
    PRIMARY KEY (emp_id, leave_type)
);

CREATE TABLE tickets (
    ticket_id       bigserial PRIMARY KEY,
    emp_id          text NOT NULL REFERENCES employees(emp_id),
    category        text NOT NULL CHECK (category IN ('hr', 'it', 'payroll', 'facilities', 'other')),
    subject         text NOT NULL,
    body            text NOT NULL,
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'closed')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    idempotency_key text UNIQUE
);

CREATE TABLE policy_docs (
    doc_id         text PRIMARY KEY,
    title          text NOT NULL,
    version        text NOT NULL,
    effective_date date NOT NULL,
    file_path      text NOT NULL,
    content_sha    text NOT NULL
);

CREATE TABLE policy_chunks (
    chunk_id      bigserial PRIMARY KEY,
    doc_id        text NOT NULL REFERENCES policy_docs(doc_id) ON DELETE CASCADE,
    section       text NOT NULL,
    section_title text NOT NULL,
    chunk_index   int NOT NULL,
    content       text NOT NULL,
    embedding     vector(384)
);

CREATE INDEX policy_chunks_embedding_idx ON policy_chunks USING hnsw (embedding vector_cosine_ops);

CREATE TABLE audit_log (
    id          bigserial PRIMARY KEY,
    ts          timestamptz NOT NULL DEFAULT now(),
    request_id  uuid NOT NULL,
    employee_id text,
    channel     text NOT NULL CHECK (channel IN ('typed', 'voice')),
    stage       text NOT NULL CHECK (stage IN ('inbound', 'retrieved_chunk', 'tool_call', 'outbound')),
    tool_name   text,
    tool_args   jsonb,
    decision    text NOT NULL CHECK (decision IN ('allow', 'redact', 'refuse', 'block')),
    code        text NOT NULL,
    reason      text,
    latency_ms  int
);

CREATE INDEX audit_log_request_idx ON audit_log (request_id);
CREATE INDEX audit_log_ts_idx ON audit_log (ts DESC);

-- Least-privilege roles
CREATE ROLE helpdesk_mcp LOGIN PASSWORD 'mcp_pw_change_me';
GRANT SELECT ON employees, leave_balances, tickets, policy_chunks, policy_docs TO helpdesk_mcp;
GRANT INSERT ON tickets TO helpdesk_mcp;
GRANT USAGE ON SEQUENCE tickets_ticket_id_seq TO helpdesk_mcp;

CREATE ROLE helpdesk_app LOGIN PASSWORD 'app_pw_change_me';
GRANT SELECT ON policy_chunks, policy_docs TO helpdesk_app;
GRANT SELECT, INSERT ON audit_log TO helpdesk_app;
GRANT USAGE ON SEQUENCE audit_log_id_seq TO helpdesk_app;

CREATE ROLE helpdesk_ingest LOGIN PASSWORD 'ingest_pw_change_me';
GRANT SELECT, INSERT, UPDATE, DELETE ON policy_docs, policy_chunks TO helpdesk_ingest;
GRANT USAGE ON SEQUENCE policy_chunks_chunk_id_seq TO helpdesk_ingest;

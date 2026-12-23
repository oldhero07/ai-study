-- Synthetic development database. Add separate runtime roles before enabling tools.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE employees (
    employee_id TEXT PRIMARY KEY CHECK (employee_id ~ '^E[0-9]{3}$'),
    department TEXT NOT NULL,
    manager_id TEXT REFERENCES employees(employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
CREATE TABLE leave_balances (
    employee_id TEXT NOT NULL REFERENCES employees(employee_id),
    leave_type TEXT NOT NULL CHECK (leave_type IN ('annual', 'sick')),
    allocation NUMERIC(5,1) NOT NULL CHECK (allocation >= 0),
    used NUMERIC(5,1) NOT NULL CHECK (used >= 0 AND used <= allocation),
    as_of DATE NOT NULL,
    PRIMARY KEY (employee_id, leave_type)
);
CREATE TABLE policy_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    section TEXT NOT NULL,
    content TEXT NOT NULL,
    embedding_model TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL
);
CREATE TABLE tickets (
    ticket_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id TEXT NOT NULL REFERENCES employees(employee_id),
    category TEXT NOT NULL CHECK (category IN ('HR', 'IT')),
    summary TEXT NOT NULL CHECK (length(summary) BETWEEN 3 AND 300),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    request_key TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE decision_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL,
    stage TEXT NOT NULL,
    decision_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

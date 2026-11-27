-- The browser keeps a request ID before sending an instruction. Keeping its
-- outcome here lets another process recover it without performing the add again.
CREATE TABLE assistant_requests (
    session_id uuid NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    request_id uuid NOT NULL,
    turn_id uuid NOT NULL,
    fingerprint text NOT NULL,
    operation_id uuid NOT NULL,
    response jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(session_id, request_id)
);
ALTER TABLE sessions ADD COLUMN last_response jsonb;
CREATE INDEX sessions_expiry ON sessions(expires_at);

ALTER TABLE sessions ADD COLUMN merchant_recovery boolean NOT NULL DEFAULT false;

CREATE TABLE merchant_operation_receipts (
    session_id uuid NOT NULL,
    operation_id uuid NOT NULL,
    receipt jsonb NOT NULL,
    expires_at timestamptz NOT NULL DEFAULT clock_timestamp() + interval '7 days',
    PRIMARY KEY (session_id, operation_id)
);
CREATE INDEX merchant_operation_receipts_expiry ON merchant_operation_receipts(expires_at);

-- A committed effect and its merchant recovery record must survive together.
CREATE FUNCTION archive_merchant_receipt() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM sessions WHERE session_id=NEW.session_id AND merchant_recovery) THEN
        INSERT INTO merchant_operation_receipts(session_id,operation_id,receipt)
        VALUES (NEW.session_id,NEW.operation_id,
                CASE WHEN TG_TABLE_NAME='cart_adjustments' THEN to_jsonb(NEW)->'receipt'
                     ELSE to_jsonb(NEW) END);
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER archive_merchant_add AFTER INSERT ON operation_receipts
FOR EACH ROW EXECUTE FUNCTION archive_merchant_receipt();
CREATE TRIGGER archive_merchant_adjustment AFTER INSERT ON cart_adjustments
FOR EACH ROW EXECUTE FUNCTION archive_merchant_receipt();

CREATE TABLE admin_sessions (
    admin_id uuid PRIMARY KEY,
    credential_hash text NOT NULL,
    expires_at timestamptz NOT NULL
);
CREATE INDEX admin_sessions_expiry ON admin_sessions(expires_at);

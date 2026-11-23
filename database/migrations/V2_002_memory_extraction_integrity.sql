-- V2_002_memory_extraction_integrity.sql
-- Add stable job ownership and item-level extraction progress.
-- REVIEW AND ISOLATED TEST REQUIRED BEFORE PRODUCTION EXECUTION.

BEGIN;

ALTER TABLE public.memory_extraction_jobs
    ADD COLUMN claim_token UUID;

ALTER TABLE public.memory_extraction_jobs
    ADD CONSTRAINT memory_jobs_processing_claim_token
    CHECK (
        status <> 'processing'
        OR claim_token IS NOT NULL
    ) NOT VALID;

CREATE TABLE public.memory_extraction_snapshots (
    job_id BIGINT PRIMARY KEY
        REFERENCES public.memory_extraction_jobs(id)
        ON DELETE RESTRICT,

    expected_count INTEGER NOT NULL
        CHECK (expected_count >= 0),

    status VARCHAR(20) NOT NULL DEFAULT 'building'
        CHECK (status IN ('building', 'ready')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ready_at TIMESTAMPTZ,

    CONSTRAINT memory_snapshots_ready_timestamp
        CHECK (
            (status = 'building' AND ready_at IS NULL)
            OR
            (status = 'ready' AND ready_at IS NOT NULL)
        )
);

CREATE TABLE public.memory_extraction_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    job_id BIGINT NOT NULL
        REFERENCES public.memory_extraction_snapshots(job_id)
        ON DELETE RESTRICT,

    item_index INTEGER NOT NULL
        CHECK (item_index >= 0),

    content TEXT NOT NULL
        CHECK (length(btrim(content)) > 0),

    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (
            status IN (
                'pending',
                'processing',
                'completed',
                'failed'
            )
        ),

    attempts INTEGER NOT NULL DEFAULT 0
        CHECK (attempts >= 0),

    max_attempts INTEGER NOT NULL DEFAULT 3
        CHECK (max_attempts > 0),

    claim_token UUID,
    locked_until TIMESTAMPTZ,

    last_error_type VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,

    CONSTRAINT memory_items_unique_position
        UNIQUE (job_id, item_index),

    CONSTRAINT memory_items_attempts_limit
        CHECK (attempts <= max_attempts),

    CONSTRAINT memory_items_processing_lease
        CHECK (
            status <> 'processing'
            OR (
                claim_token IS NOT NULL
                AND locked_until IS NOT NULL
            )
        ),

    CONSTRAINT memory_items_completed_timestamp
        CHECK (
            status <> 'completed'
            OR completed_at IS NOT NULL
        )
);

CREATE INDEX idx_memory_items_pending
ON public.memory_extraction_items (
    status,
    job_id,
    item_index
);

CREATE INDEX idx_memory_items_processing_lease
ON public.memory_extraction_items (
    status,
    locked_until
);

CREATE OR REPLACE FUNCTION
public.memory_snapshot_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    actual_count INTEGER;
    first_index INTEGER;
    last_index INTEGER;
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.status = 'ready' THEN
        IF NEW.expected_count IS DISTINCT FROM OLD.expected_count
           OR NEW.status IS DISTINCT FROM OLD.status
           OR NEW.ready_at IS DISTINCT FROM OLD.ready_at
        THEN
            RAISE EXCEPTION
                'Ready memory snapshot is immutable';
        END IF;
    END IF;

    IF NEW.status = 'ready' THEN
        SELECT COUNT(*), MIN(item_index), MAX(item_index)
        INTO actual_count, first_index, last_index
        FROM public.memory_extraction_items
        WHERE job_id = NEW.job_id;

        IF actual_count <> NEW.expected_count
           OR (
               NEW.expected_count > 0
               AND (
                   first_index <> 0
                   OR last_index <> NEW.expected_count - 1
               )
           )
        THEN
            RAISE EXCEPTION
                'Memory snapshot item count or order mismatch';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_memory_snapshot_guard
BEFORE INSERT OR UPDATE
ON public.memory_extraction_snapshots
FOR EACH ROW
EXECUTE FUNCTION public.memory_snapshot_guard();

CREATE OR REPLACE FUNCTION
public.memory_snapshot_item_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
DECLARE
    snapshot_status VARCHAR(20);
    snapshot_expected_count INTEGER;
BEGIN
    SELECT status, expected_count
    INTO snapshot_status, snapshot_expected_count
    FROM public.memory_extraction_snapshots
    WHERE job_id = COALESCE(NEW.job_id, OLD.job_id)
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Memory snapshot not found';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF snapshot_status <> 'building' THEN
            RAISE EXCEPTION
                'Cannot insert items into ready snapshot';
        END IF;

        IF NEW.item_index >= snapshot_expected_count THEN
            RAISE EXCEPTION
                'Memory snapshot item index exceeds expected count';
        END IF;

    ELSIF TG_OP = 'UPDATE' THEN
        IF NEW.job_id IS DISTINCT FROM OLD.job_id
           OR NEW.item_index IS DISTINCT FROM OLD.item_index
           OR NEW.content IS DISTINCT FROM OLD.content
        THEN
            RAISE EXCEPTION
                'Memory snapshot item identity is immutable';
        END IF;

    ELSIF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'Memory snapshot items cannot be deleted';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_memory_snapshot_item_guard
BEFORE INSERT OR UPDATE OR DELETE
ON public.memory_extraction_items
FOR EACH ROW
EXECUTE FUNCTION public.memory_snapshot_item_guard();

COMMIT;
-- V2_001_memory_extraction_jobs.sql
-- Durable asynchronous memory extraction queue.
-- REVIEW REQUIRED BEFORE PRODUCTION EXECUTION.
-- This migration must be applied only after an approved backup.

BEGIN;

CREATE TABLE IF NOT EXISTS public.memory_extraction_jobs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    message_id BIGINT NOT NULL UNIQUE
        REFERENCES public.chat_messages(id)
        ON DELETE RESTRICT,

    session_id VARCHAR NOT NULL,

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

    next_run_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    locked_until TIMESTAMPTZ,

    last_error_type VARCHAR(100),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    completed_at TIMESTAMPTZ,

    CONSTRAINT memory_jobs_attempts_limit
        CHECK (attempts <= max_attempts),

    CONSTRAINT memory_jobs_processing_lock
        CHECK (
            status <> 'processing'
            OR locked_until IS NOT NULL
        ),

    CONSTRAINT memory_jobs_completed_timestamp
        CHECK (
            status <> 'completed'
            OR completed_at IS NOT NULL
        )
);

CREATE INDEX IF NOT EXISTS
    idx_memory_jobs_pending
ON public.memory_extraction_jobs (
    status,
    next_run_at,
    id
);

CREATE INDEX IF NOT EXISTS
    idx_memory_jobs_processing_lease
ON public.memory_extraction_jobs (
    status,
    locked_until
);

CREATE INDEX IF NOT EXISTS
    idx_memory_jobs_session
ON public.memory_extraction_jobs (
    session_id
);

COMMIT;
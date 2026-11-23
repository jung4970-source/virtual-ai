-- V2_003_memory_snapshot_identity_guard.sql
-- Prevent deletion and identity changes of extraction snapshots.
-- Requires V2_001 and V2_002.
-- REVIEW AND ISOLATED TEST REQUIRED BEFORE PRODUCTION EXECUTION.

BEGIN;

CREATE OR REPLACE FUNCTION
public.memory_snapshot_identity_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'Memory extraction snapshots cannot be deleted';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF NEW.job_id IS DISTINCT FROM OLD.job_id THEN
            RAISE EXCEPTION
                'Memory extraction snapshot job_id is immutable';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_memory_snapshot_identity_guard
BEFORE UPDATE OR DELETE
ON public.memory_extraction_snapshots
FOR EACH ROW
EXECUTE FUNCTION public.memory_snapshot_identity_guard();

COMMIT;
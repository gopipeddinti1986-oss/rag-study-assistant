-- Review only. Run separately after approval and confirmation of the API owner role.
BEGIN;
SET LOCAL lock_timeout = '5s';
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_history ENABLE ROW LEVEL SECURITY;
REVOKE ALL PRIVILEGES ON TABLE public.users, public.chat_history FROM PUBLIC, anon, authenticated;
DO $check$
DECLARE
    tbl text;
    seq_name text;
    client text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['public.users','public.chat_history'] LOOP
        seq_name := pg_get_serial_sequence(tbl,'id');
        IF seq_name IS NOT NULL THEN
            EXECUTE format('REVOKE ALL PRIVILEGES ON SEQUENCE %s FROM PUBLIC, anon, authenticated', seq_name);
        END IF;
        FOREACH client IN ARRAY ARRAY['anon','authenticated'] LOOP
            IF has_table_privilege(client,tbl,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')
               OR has_any_column_privilege(client,tbl,'SELECT,INSERT,UPDATE') THEN
                RAISE EXCEPTION 'Residual client grants detected';
            END IF;
        END LOOP;
    END LOOP;
END
$check$;
COMMIT;

-- Optional post-Alembic installation. Requires vector in public or extensions.
BEGIN;
SET LOCAL search_path = pg_catalog, extensions, public;
SET LOCAL lock_timeout = '5s';
CREATE TABLE public.study_vectors (
    user_id integer NOT NULL,
    document_id uuid NOT NULL,
    vector_key varchar(256) NOT NULL,
    model text NOT NULL,
    body text NOT NULL,
    embedding vector(384) NOT NULL,
    PRIMARY KEY (user_id, document_id, vector_key),
    FOREIGN KEY (user_id, document_id) REFERENCES public.documents(user_id, id) ON DELETE CASCADE
);
ALTER TABLE public.study_vectors ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.study_vectors FROM PUBLIC;
DO $acl$
DECLARE client text;
BEGIN
    FOR client IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
        EXECUTE format('REVOKE ALL ON public.study_vectors FROM %I', client);
        IF has_table_privilege(client,'public.study_vectors','SELECT,INSERT,UPDATE,DELETE,TRUNCATE')
        THEN RAISE EXCEPTION 'Unexpected client access'; END IF;
    END LOOP;
END $acl$;
COMMIT;

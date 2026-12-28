"""Windows release rehearsal. Always creates a new disposable local cluster."""
import os, secrets, shutil, socket, subprocess as sp, sys, tempfile, pathlib, psycopg
os.environ.update(HF_HUB_OFFLINE="1",RUN_RAG_EVAL="1",OMP_NUM_THREADS="2")
bin = pathlib.Path('.venv/pg/node_modules/@embedded-postgres/windows-x64/native/bin').resolve()
with tempfile.TemporaryDirectory(dir='.venv/pg') as root:
    path = pathlib.Path(root).resolve()
    data = path / "data"
    pw = secrets.token_hex(20)
    (path/'pw').write_text(pw+'\n')
    def run(binary,*args):
        sp.run([bin/(binary+'.exe'),'-D',data,*args],check=True,timeout=90,stdout=sp.DEVNULL)
    run('initdb','--no-sync','-U','postgres','-A','scram-sha-256','--pwfile',path/'pw','-E','UTF8','--locale=C')
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        port = s.getsockname()[1]
    run('pg_ctl','-l',path/'log','-o',f'-h 127.0.0.1 -p {port}','-w','start')
    try:
        with psycopg.connect(host="127.0.0.1", user="postgres", password=pw, port=port, dbname="postgres", autocommit=True) as conn:
            conn.execute("CREATE ROLE anon NOLOGIN")
            conn.execute("CREATE ROLE authenticated NOLOGIN")
            conn.execute(psycopg.sql.SQL("CREATE ROLE qa_owner LOGIN PASSWORD {}").format(psycopg.sql.Literal(pw)))
            conn.execute("GRANT anon, authenticated TO qa_owner WITH INHERIT FALSE")
            conn.execute("CREATE DATABASE rag_test_release OWNER qa_owner")
        os.environ['TEST_DATABASE_URL']=f'postgresql://qa_owner:{pw}@127.0.0.1:{port}/rag_test_release'
        r=sp.run([sys.executable,'-m','pytest','-q','--tb=short'],stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
        print(r.stdout.replace(pw,'[redacted]')[-2300:])
    finally:
        run('pg_ctl','-m','fast','-w','stop')
    if r.returncode:
        sys.exit(r.returncode)
    # Only the stopped, temporary test cluster is copied. Never accept an external data path.
    restored = path / "restored"
    shutil.copytree(data, restored)
    data = restored
    run("pg_ctl", "-l", path/"restore.log", "-o", f"-h 127.0.0.1 -p {port}", "-w", "start")
    try:
        with psycopg.connect(host="127.0.0.1", port=port, user="qa_owner", password=pw,
                             dbname="rag_test_release") as conn:
            assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == ("0009",)
            assert conn.execute(
                "SELECT count(*) FROM users u JOIN chat_history h ON h.user_email=u.email "
                "WHERE u.email='old@example.org' AND u.hashed_password='x' AND h.question='q' AND h.answer='a'"
            ).fetchone() == (1,)
            assert conn.execute("SELECT has_table_privilege('anon','users','SELECT')").fetchone() == (False,)
            print("Restored stopped test cluster, verified migration, fixture and ACL")
    finally:
        run("pg_ctl","-m","fast","-w","stop")

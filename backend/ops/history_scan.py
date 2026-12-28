"""Pattern triage only. No matched lines, values, paths or commit messages are printed."""
from collections import Counter
import re
import subprocess

patterns = {
    "private_key": rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "token": rb"(?:gsk_|gh[pousr]_|github_pat_|sb_secret_|sk-proj-)[A-Za-z0-9_-]{25,}|eyJ[\w-]{14,}\.[\w-]{14,}\.[\w-]{14,}",
    "database_url": rb"postgres(?:ql)?(?:\+psycopg)?://[^\s:]+:[^<>\s@]{8,}@",
    "assignment": rb"""(?im)^\s*(SECRET_KEY|GROQ_API_KEY|SUPABASE_SERVICE_ROLE_KEY|SMTP_PASSWORD)\s*=\s*['"]?(?!replace-with|your-)[A-Za-z0-9+/_=-]{24,}""",
}


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


hits = Counter()
objects = git("rev-list", "--objects", "--all", "--no-object-names")
info = subprocess.check_output(["git", "cat-file", "--batch-check"], input=objects)
blobs = {line.split()[0] for line in info.splitlines() if line.split()[1] == b"blob"}
with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as reader:
    for oid in blobs:
        reader.stdin.write(oid + b"\n")
        reader.stdin.flush()
        size = int(reader.stdout.readline().split()[2])
        data = reader.stdout.read(size)
        assert reader.stdout.read(1) == b"\n"
        for label, pattern in patterns.items():
            if re.search(pattern, data):
                hits[label] += 1
    reader.stdin.close()
print("Reachable blobs", len(blobs), "candidate counts", dict(hits))

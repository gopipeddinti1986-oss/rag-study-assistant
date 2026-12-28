# JWT signing key rotation plan

## Phase 11A hold

Rotation was authorized subject to the data-loss stop condition. No replacement was staged or activated. Render applies changed settings on deployment. Restarting the current build invalidates ephemeral local files, potentially including SQLite, uploads and vectors. Resolve the database mismatch and preserve local state before proceeding. Use only the existing verified build. Expect a session reset and possible temporary interruption. Check that the dedicated QA token is still valid immediately before rotation. If expired, obtain a fresh baseline first. Require rejection afterward while still within its original lifetime, then reauthenticate and verify the new profile response.

**Approval required. No hosted key was changed.** Treat the earlier screenshot and the historical assignment in backend/app/auth/jwt.py as potential exposure. The history scan is pattern-based and cannot prove absence of other credentials. Never reproduce the matched value. Review incident scope and logs separately.

1. Confirm the service, token issuer, deployed version and any shared verifiers. Preserve access logs under restricted retention and identify the rotation window. Protect any originals on ephemeral storage before a service restart.
2. Generate at least 48 random bytes inside a trusted password or secret manager. Use different values for staging and production. Store the new JWT signing key only in the backend SECRET_KEY environment variable. Never use the database password, Supabase service key or Groq credential as a signing key.
3. After explicit approval, drain old processes and streams, replace the signing key and restart every verifier together. Do not accept signatures from the exposed key during a grace period. Render settings may trigger a deployment. Coordinate the operation with the release freeze.
4. Verify a previously issued synthetic token returns 401, fresh login succeeds, protected endpoints work and logout invalidates the new token. Monitor authentication errors without recording credentials. Existing users must sign in again. Password hashes are unchanged. Recovery links use separate random tokens and are not revoked by changing the JWT key.
5. On failure, issue another fresh secret and use it with a compatible build. Never restore a disclosed secret or roll back to a hardcoded key. Decide separately whether history cleanup and incident notification are needed. Rewriting history would require coordination and approval.

The candidate rejects missing, short, placeholder and low-diversity production keys. Development and tests use process-local random material if no key is supplied. Render cannot select development mode. Supply a strong explicit key for any persistent session environment.

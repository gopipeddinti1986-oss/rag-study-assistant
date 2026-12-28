# Study conversations

Study chat opens the most recently active conversation. Choose **New chat** to start another, or type a question to start the first chat automatically. Choose an indexed document under **Sources** to limit retrieval. Select **All indexed documents** to search the entire account. Changing this selection keeps the transcript visible and starts a fresh context window.

Use the chat picker and **Older chats** or **Newer chats** to switch threads. **Load earlier messages** expands the transcript. Expand a reply's **Sources** to read the original quote and open the matching page when available. Deleting a conversation removes its messages and citation snapshots. It leaves uploaded documents and any original standalone question intact.

**Continue an earlier question** copies a legacy question and answer into a new chat. Older answers have no stored citations. The original /ask, /ask/stream and /history remain available.

## Authenticated endpoints

| Method and path | Behavior |
| --- | --- |
| POST /conversations | Accepts optional title, document_id and history_id. Returns 201 with the created thread. |
| GET /conversations | Lists recent activity first with limit 1–50, offset and next_offset. Refresh the first page after changes. |
| PATCH /conversations/{id} | Changes title or document_id. Explicit null clears the document selection. |
| DELETE /conversations/{id} | Cascades to messages and returns 204. |
| GET /conversations/{id}/messages | Returns conversation, ordered messages and next_before. Request earlier messages with before and limit 1–100. |
| POST /conversations/{id}/messages/stream | Accepts question and optional revision. Returns server-sent events. |

Send the current revision with a question to detect stale tabs. A successful stream produces token events followed by sources and done. Each token event carries a complete statement. The server commits the question, answer, citations, title and new revision together before done. A provider failure or a concurrent edit prevents a partial turn from being committed. After a disconnect, reload the thread before retrying because the final commit may have reached the server.

## Context and privacy

The server derives ownership from the JWT. Malformed UUIDs return 422. Unknown or inaccessible threads return 404. A pinned document UUID is a durable selection. Removing the file leaves the selection unavailable until the user changes it, avoiding an automatic expansion to the whole library. Historical citations retain their quoted text even if the file is deleted. Delete the conversation to remove those snapshots.

At most four recent complete question and answer pairs are included in conversation_history. The serialized history is capped at 3,072 UTF-8 bytes including JSON escaping, a conservative bound for byte-based tokenizers. An oversized pair ends selection. The server sends the original question separately and can append up to 400 characters of the preceding question to the search query for follow-ups. Fresh passages are the only evidence. The [retrieval limits](RAG.md) still apply, including the 900-token generation cap. Citation checks validate excerpts and source IDs. They cannot prove that an interpretation is correct.

## Migration and checks

Follow [database preparation](DATABASE.md) and take a backup. From backend on a versioned staging database, run the following.

```sh
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

Expect revision 0006. Downgrading to 0005 removes citation snapshots, scope, history boundaries and revisions. Rehearse rollback only on a disposable copy.

Run `python -m pytest tests/test_conversations.py -q` with the isolated settings in DATABASE.md. In frontend run `npm test`, `npm run lint` and `npm run build`. The stream tests use simulated provider responses. Verify an actual Groq conversation with two accounts in staging before rollout.

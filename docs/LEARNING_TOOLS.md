# Learning tools

Select **Learning tools** on the dashboard. Choose one to four ready, indexed documents and a tool. Saved material is private to the account. The picker loads 20 entries per page for each tool.

| Tool | Use |
| --- | --- |
| Summary | Review concepts, revision points and sources. Select one document and enter inclusive page numbers for a chapter. |
| Quiz | Choose 1–10 questions, difficulty and format. Submit to save an attempt. The most recent ten results can be reopened. |
| Flashcards | Reveal answers, edit cards and record recall. Due cards appear first on reopening a deck. |
| Study notes | Open headings, definitions, highlighted concepts and revision points. Export UTF-8 text with excerpts and page references. |
| Practice | Use a specific topic or exam-style prompts. Reveal worked answers without creating graded attempts. |

## Limits and evidence

Chapter numbers correspond to the [document page mapping](DOCUMENTS.md). The application does not infer printed page offsets or chapter boundaries. Without a topic, the service samples up to 24 indexed passages across the selected documents. It gives priority to the beginning and end of each range, fills gaps and restores reading order. It reports how many passages fit in the configured RAG context budget. A summary of a sample can miss details. Narrow the page range for close study.

With a topic, [hybrid retrieval](RAG.md) searches the selected document IDs within the current user's collection. The generator uses up to 16 relevant results. An empty search or unsupported response yields HTTP 422. Missing document ownership yields 404. Unavailable indexes yield 409 or 503. The API limits generation to ten requests per minute per client IP.

The generator receives JSON data and an output schema. It must supply a source label and contiguous excerpt for every item. The server validates field types, lengths, counts, option sets and correct-answer membership. It rejects duplicate prompts within a set after punctuation and case normalization. A malformed or duplicate response yields 502 and a provider failure yields 503. Nothing is saved until the entire result validates. The backend supplies source identifiers and locations. Quote verification establishes provenance. Review the claim and explanation against the excerpt before relying on them.

Saved materials retain their original excerpts after a document is removed. Manual card edits are labeled, and the original excerpt remains visible. A missing source disables preview. Model generation uses the configured Groq account with a 4096-token completion limit. Tests simulate that service.

## Assessment and review

The server grades objective questions against stored answers. For descriptive items, write a response, compare it with the provided answer and explicitly mark it correct or incorrect. Attempts preserve the response, grading method, explanation and citation. Scores are for personal practice and include self-assessed answers.

A correct flashcard review schedules the next review after one day, then doubles the interval up to 90 days. An incorrect review resets the interval and schedules another attempt in ten minutes. Editing resets the schedule and keeps lifetime counts. Cards can be read before their due time. Repeated ratings before the scheduled time return 409.

## API and upgrade

All endpoints require the app bearer token. Material kinds are summary, quiz, flashcards, notes and practice.

| Request | Behavior |
| --- | --- |
| POST /learning/generate | Accept kind, document_ids and optional topic. Chapter mode uses first_page and last_page. Question settings include count, difficulty, format and practice style. |
| GET /learning/{kind} | List saved materials with offset and next_offset. |
| GET /learning/{kind}/{id} | Reopen a saved item or deck. |
| POST /learning/quiz/{id}/attempts | Supply answers in order and self_marks keyed by zero-based descriptive question index. |
| PATCH /learning/cards/{id} | Supply edited front and back. |
| POST /learning/cards/{id}/review | Supply a boolean correct value. |
| GET /learning/notes/{id}/export | Download a summary or notes as text. |

Follow [database preparation](DATABASE.md) before applying revision 0007. Back up and rehearse on a disposable staging copy. From backend run the following.

```sh
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

Revision 0007 extends the existing quiz, question, attempt, flashcard and study note tables. Existing rows without generation metadata remain preserved outside the generated library. Downgrading discards metadata, deck membership and review state. Run `python -m pytest tests/test_learning.py -q` in the isolated test configuration. From frontend run `npm test`, `npm run lint` and `npm run build`.

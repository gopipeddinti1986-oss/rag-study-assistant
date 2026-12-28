// In-memory PostgreSQL only. No connection string or hosted data.
import assert from "node:assert/strict";
import { PGlite } from "@electric-sql/pglite";
import { vector } from "@electric-sql/pglite-pgvector";
import { readFileSync } from "node:fs";
const { passages, questions, vectors, queries, model, supplement_pages } = JSON.parse(readFileSync(0, "utf8"));
const source = i => supplement_pages.includes(i+1) ? "supplement" : "course";
const pg = new PGlite({extensions: {vector}});
await pg.exec(`
CREATE EXTENSION vector;
CREATE TABLE docs(owner_id int, doc text, filename text, PRIMARY KEY(owner_id,doc));
CREATE TABLE chunks(
 owner_id int, doc text, page int CHECK(page>0), model text NOT NULL,
 body text NOT NULL, embedding vector(384) NOT NULL,
 words tsvector GENERATED ALWAYS AS (to_tsvector('english',body)) STORED,
 PRIMARY KEY(owner_id,doc,page,model),
 FOREIGN KEY(owner_id,doc) REFERENCES docs ON DELETE CASCADE);
CREATE INDEX semantic ON chunks USING hnsw(embedding vector_cosine_ops);
CREATE INDEX lexical ON chunks USING gin(words);
INSERT INTO docs VALUES(1,'course','course.pdf'),(1,'supplement','supplement.pdf'),(2,'other','other.pdf');
`);
async function index(owner, doc, i) {
  await pg.query("INSERT INTO chunks(owner_id, doc, page, model, body, embedding) VALUES ($1,$2,$3,$4,$5,$6::vector)",
    [owner,doc,i+1,model,passages[i],JSON.stringify(vectors[i])]);
}
const start = performance.now();
for(let i=0;i<passages.length;i++) await index(1,source(i),i);
const index_ms = performance.now()-start;
await index(2,"other",0);
await assert.rejects(pg.query("SELECT '[1,2]'::vector(384)"));
async function search(i, owner=1, doc=["course","supplement"], version=model) {
  const result = await pg.query(`
    WITH matches AS (
      SELECT c.doc AS document_id, d.filename, c.page, c.body AS text,
             c.doc || ':' || c.page AS id,
             1-(embedding <=> $1::vector) AS similarity,
             ts_rank_cd(words, to_tsquery('english',$2)) AS lexical
      FROM chunks c JOIN docs d USING(owner_id,doc)
      WHERE c.owner_id=$3 AND c.doc=ANY($4::text[]) AND c.model=$5
      ORDER BY embedding <=> $1::vector LIMIT 40
    )
    SELECT *, similarity*0.75+0.25*coalesce(lexical/nullif(max(lexical) over(),0),0) AS score
    FROM matches WHERE similarity >= greatest(0.32,least(0.50,0.70*(SELECT max(similarity) FROM matches))) ORDER BY score DESC, page LIMIT 3`,
    [JSON.stringify(queries[i]),questions[i][0].match(/[a-z0-9]+/gi).join(" | "),owner,[doc].flat(),version]);
  return result.rows;
}
assert.deepEqual(await search(0,2),[]);
assert.deepEqual(await search(0,1,"other"),[]);
assert.deepEqual(await search(0,1,"course","wrong"),[]);
const results = [], times = [];
for(let i=0;i<queries.length;i++){
  const before = performance.now();
  const rows = await search(i);
  times.push(performance.now()-before);
  for(const row of rows) {
    assert.equal(row.filename,source(row.page-1)+".pdf");
    assert.equal(row.text,passages[row.page-1]);
  }
  results.push(rows);
}
await pg.exec("DELETE FROM docs WHERE owner_id=1");
assert.deepEqual(await search(0),[]);
assert.equal((await pg.query("SELECT count(*)::int AS n FROM chunks")).rows[0].n,1);
await pg.exec("INSERT INTO docs VALUES(1,'course','course.pdf'),(1,'supplement','supplement.pdf')");
for(let i=0;i<passages.length;i++) await index(1,source(i),i);
assert.deepEqual((await search(0)).map(r=>r.id),results[0].map(r=>r.id));
await pg.close();
console.log(JSON.stringify({results,times,index_ms}));

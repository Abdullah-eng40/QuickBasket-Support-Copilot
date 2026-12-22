# Spec: Help center knowledge base

Status: Draft
Rules: K1 to K8. Feature 4 in the Phase 2 client brief.

## Goal
Index the supplied help center pages in Pinecone and return short, relevant, cited passages to the customer assistant. Help answers must come only from `data/help/`.

## Acceptance criteria
| ID | Given | When | Then |
|---|---|---|---|
| K1 | Markdown help pages in `data/help/` | loaded | one LangChain `Document` per `.md`, with `file` and first `# ` heading as `title` |
| K2a | pages with `## ` sections | split | chunks start at section boundaries and carry `file`, `title`, `heading`, and `source` metadata |
| K2b | a section longer than 800 characters | split | chunks are at most 800 characters and adjacent chunks have a small overlap |
| K3 | a configured embedding model | page chunks and query | both use that same model; no Gemini `task_type` override |
| K4a | `PINECONE_API_KEY` and `PINECONE_INDEX_NAME` are configured | client is built | the Pinecone SDK connects to the configured hosted index |
| K4b | index does not exist | setup is run | a serverless cosine index is created with configured dimension, cloud, and region |
| K5a | a help collection | rebuild command runs | old collection is replaced, all chunks are indexed, and page/chunk totals are printed |
| K5b | same help pages | index is rebuilt twice | the reported counts stay the same and collection has no duplicates |
| K6 | a query matching help text | searched | up to three best chunks are returned in descending score order with text, source, file, score |
| K7 | best result is below `MIN_SCORE` | searched | `found` is false and `results` is empty |
| K8 | Pinecone search raises an error | searched | `found` is false, a clear error is returned, and caller does not crash |
| P3 | configured embedding and Pinecone client | `python -m copilot.config rag` runs | prints embedding length and `Pinecone OK` |
| P4 | test helpers | called | fake embeddings are deterministic (size 64); an in-memory vector store is isolated |
| P5 | local database path | Git checks ignored files | `db/` is ignored; no local vector database path is used |
| P6 | setup | offline tests run | at least three setup tests pass without Wi-Fi, `.env`, Gemini, or Pinecone Cloud |
| P7 | Phase 1 suite | run | all existing Phase 1 tests still pass |

## Fixture note
The supplied Phase 2 bundle contains help pages but no order fixture. Existing `data/orders.json` does not align with the supplied Phase 2 customers or attack cases (including `C-108` / `QB-1008`). Do not infer or fabricate missing order contents. Resolve the fixture source before customer-agent implementation or customer-data evals are considered meaningful.

## Vector backend decision
Pinecone replaces the Qdrant-specific backend described in `TECH-REQUIREMENTS-PHASE-2.md` per the project owner's direction. Pinecone is hosted; tests use LangChain's in-memory vector store and never require a Pinecone account. The configured `PINECONE_NAMESPACE` is cleared and reindexed for rebuilds; the hosted index is created only when missing.

## Not included
Customer-facing agent/API, staff tickets, web UI, hybrid search, or live-model eval execution.

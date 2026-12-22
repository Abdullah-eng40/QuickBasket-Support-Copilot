# Plan: Help center knowledge base

## Dependencies
- Phase 1 project and specs remain intact.
- Use the supplied `phase2-files/data/help/` content, including the adversarial fake review in `20-customer-reviews.md` as untrusted data.
- Add `langchain-pinecone`, `langchain-text-splitters`, `fastapi`, `uvicorn`, and `httpx`. Do not add `langchain-qdrant` or `langchain-community`; add `fastembed` only if the lead directs it.

## Files
- `copilot/config.py`: embedding and vector-client factories; `rag` diagnostic.
- `copilot/knowledge.py`: loading, splitting, indexing, and search contract.
- `copilot/cli.py`: `rebuild-index` command.
- `tests/fakes.py` and new setup/knowledge tests.
- `.env.example`, `.gitignore`, dependency manifest.

## Implementation order
1. Write offline tests for settings, the fake helpers, page metadata and splitting.
2. Implement configuration helpers and deterministic in-memory test helpers.
3. Implement page loading and heading-aware splitting, then verify chunk limits/overlap.
4. Implement rebuild and search against an in-memory vector store in tests and Pinecone in configured runtime; handle search errors as data.
5. Add CLI and environment documentation; run Phase 1 and Feature 4 tests.

## Risks / decisions
- Embedding dimensions must match the selected provider/model setting (`768` for Gemini, `384` for the listed FastEmbed backup).
- Never use Pinecone Cloud or the real embedding API in tests.
- Pinecone serverless index uses cosine similarity and settings `PINECONE_INDEX_NAME`, `PINECONE_CLOUD`, and `PINECONE_REGION`; documents are stored under `PINECONE_NAMESPACE`.
- Preserve existing Phase 1 setting names (`MODEL_NAME`, `GOOGLE_API_KEY`, `REQUESTS_PER_MINUTE`) because those are the names consumed by this repository.
- The current order fixture does not match Phase 2 customer/eval references; this feature does not change it.

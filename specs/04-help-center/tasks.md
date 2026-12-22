# Tasks: Help center knowledge base

- [x] **1. Tests: setup and page parsing** (P3, P4, P6, K1, K2). Done when: offline tests cover configuration selection, fake helpers, page metadata, section splitting, max size and overlap.
- [x] **2. Phase 2 dependencies and settings** (P1, P2, P5). Done when: declared dependencies and example settings match the Phase 2 technical requirements, and generated local paths are ignored. Ask before installing packages.
- [x] **3. Embedding/vector setup** (P3, P4). Done when: config factories and `rag` diagnostic work with the configured provider; fake/memory helpers remain offline.
- [ ] **4. Help loading and chunking** (K1, K2). Done when: all supplied pages load and chunks preserve the required metadata, size, and overlap.
- [ ] **5. Index rebuild and search** (K3 to K8). Done when: idempotent rebuild, ranked top-three results, cutoff, and graceful failure tests pass.
- [ ] **6. Rebuild CLI and regression check** (K5, P7). Done when: command prints stable counts and all Phase 1 plus Feature 4 tests pass.

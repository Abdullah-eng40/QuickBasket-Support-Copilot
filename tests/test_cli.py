from __future__ import annotations

from typing import Any


def test_K5_rebuild_index_command_uses_configured_dependencies_and_prints_counts(
    monkeypatch: Any,
    capsys: Any,
) -> None:
    import copilot.cli as cli

    client = object()
    embeddings = object()
    calls: list[tuple[Any, Any]] = []

    monkeypatch.setattr(cli, "get_vector_client", lambda: client, raising=False)
    monkeypatch.setattr(cli, "get_embeddings", lambda: embeddings, raising=False)

    def fake_build_index(actual_client: Any, actual_embeddings: Any) -> dict[str, int]:
        calls.append((actual_client, actual_embeddings))
        return {"pages": 20, "chunks": 53}

    monkeypatch.setattr(cli, "build_index", fake_build_index, raising=False)

    cli.main(["rebuild-index"])

    assert calls == [(client, embeddings)]
    assert capsys.readouterr().out == "Indexed 20 pages and 53 chunks.\n"

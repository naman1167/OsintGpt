"""
Knowledge Base Maintenance CLI.

Usage:
    python -m app.knowledge validate   — validate all documents
    python -m app.knowledge index      — build/rebuild FTS5 index
    python -m app.knowledge report     — print document inventory report
    python -m app.knowledge refresh    — reload cache and rebuild index
"""

from __future__ import annotations

import sys
import textwrap


def cmd_validate() -> int:
    from app.knowledge.validator import validate_all

    print("Validating knowledge base documents...\n")
    report = validate_all()

    for e in report.errors:
        print(f"[ERROR] {e.file}\n  → {e.message}")
    for w in report.warnings:
        print(f"[WARN]  {w.file}\n  → {w.message}")
    for i in report.infos:
        print(f"[INFO]  {i.file}\n  → {i.message}")

    print(f"\n{report.summary()}")
    return 0 if report.ok else 1


def cmd_index(force: bool = False) -> int:
    from app.knowledge.index import build_index

    print(f"Building FTS5 knowledge index (force_rebuild={force})...")
    count = build_index(force_rebuild=force)
    print(f"✓ Indexed {count} chunks.")
    return 0


def cmd_report() -> int:
    from app.knowledge.loader import load_all_documents

    docs = load_all_documents()
    print(f"{'ID':<45} {'Category':<16} {'Review Date':<14} {'Source File'}")
    print("-" * 120)
    for doc in docs:
        if doc.meta:
            print(
                f"{doc.meta.id:<45} {doc.meta.category:<16} "
                f"{doc.meta.review_date!s:<14} {doc.path.name}"
            )
        else:
            print(f"{'(no metadata)':<45} {'?':<16} {'?':<14} {doc.path.name}")
    print(f"\nTotal: {len(docs)} documents")
    return 0


def cmd_refresh() -> int:
    from app.knowledge.index import build_index
    from app.knowledge.loader import load_all_documents

    print("Refreshing knowledge cache and rebuilding index...")
    docs = load_all_documents(force_reload=True)
    print(f"Loaded {len(docs)} documents from disk.")
    count = build_index(force_rebuild=True)
    print(f"✓ Index rebuilt with {count} chunks.")
    return 0


def main() -> None:
    commands = {
        "validate": cmd_validate,
        "index": cmd_index,
        "report": cmd_report,
        "refresh": cmd_refresh,
    }

    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        print(
            textwrap.dedent("""
            OsintGpt Knowledge Base Maintenance CLI

            Usage:
                python -m app.knowledge <command>

            Commands:
                validate  — Validate all knowledge documents for front matter and safety
                index     — Build (or rebuild) the FTS5 search index
                report    — Print a document inventory report
                refresh   — Reload cache and rebuild index from scratch
        """).strip()
        )
        sys.exit(1)

    cmd = commands[sys.argv[1]]
    sys.exit(cmd())


if __name__ == "__main__":
    main()

"""Preserve the archived replay and redirect output to this evaluation."""
from pathlib import Path
source = Path(__file__).resolve().parent.parent / "post_migration_20261212/seed.py"
exec(compile(source.read_text(encoding="utf8"), str(source), "exec"), {"__file__": __file__})

from pathlib import Path
p=Path(__file__).resolve().parent.parent/"post_migration_20261212/seed.py"
exec(compile(p.read_text(encoding="utf8"),str(p),"exec"),{"__file__":__file__})

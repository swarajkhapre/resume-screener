"""After changing a table in app/db.py: python scripts/new_migration.py "add column x"  (from backend/)"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.db import make_engine  # noqa: E402

engine = make_engine("sqlite://")
config = Config()
config.set_main_option("script_location", str(Path(__file__).parent.parent / "app" / "migrations"))
with engine.begin() as conn:
    config.attributes["connection"] = conn
    if any((Path(__file__).parent.parent / "app/migrations/versions").glob("*.py")):
        command.upgrade(config, "head")
    command.revision(config, message=sys.argv[1], autogenerate=True)

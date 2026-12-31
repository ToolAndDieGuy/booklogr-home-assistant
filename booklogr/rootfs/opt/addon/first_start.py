"""Makes the user and the Shelf field the first time. If you rename or remove the field, it stays that way."""

from pathlib import Path
import subprocess
import sys

sys.path.insert(0, "/app")

from api.app import app
from api.auth.models import User
from api.models import Fields, Profile

DONE = Path("/data/shelf_field_made")

with app.app_context():
    if User.query.filter_by(id=1).first() is None:
        subprocess.run([sys.executable, "-m", "flask", "user", "bootstrap-single-user"], check=True, cwd="/app")
    if Profile.query.filter_by(owner_id=1).first() is None:
        sys.exit("BookLogr couldn't make its user. The lines above say why.")
    if not DONE.exists():
        if not any(field.name.casefold() == "shelf" for field in Fields.query.filter_by(owner_id=1)):
            Fields(owner_id=1, name="Shelf", field_type="selection", show_order=1).save_to_db()
            print("Made the Shelf field")
        DONE.touch()

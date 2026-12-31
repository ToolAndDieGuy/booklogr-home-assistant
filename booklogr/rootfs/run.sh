#!/usr/bin/env bash
# Gets the database ready and starts BookLogr.
set -euo pipefail

mkdir -p /data/export /data/profile_pictures
umask 077
for name in secret_key api_token; do
    [ -s "/data/$name" ] || python -c "import secrets; print(secrets.token_hex(32))" > "/data/$name"
done
umask 022

AUTH_SECRET_KEY="$(cat /data/secret_key)"
export AUTH_SECRET_KEY
export FLASK_APP=api.app
export DATABASE_URL=sqlite:////data/books.db
export EXPORT_FOLDER=/data/export
# Home Assistant has already checked who you are, so BookLogr doesn't ask again.
export SINGLE_USER_MODE=true
export AUTH_ALLOW_REGISTRATION=False
export PYTHONUNBUFFERED=1

cd /app
[ -L profile_pictures ] || { rm -rf profile_pictures; ln -s /data/profile_pictures profile_pictures; }

echo "Preparing the database"
python -m flask db upgrade
python /opt/addon/first_start.py

python /opt/addon/announce.py &

# One worker, because BookLogr remembers search results per worker.
exec gunicorn --workers 1 --threads 8 --timeout 120 --pythonpath /opt/addon \
    --bind 0.0.0.0:8099 --bind 0.0.0.0:8100 house:app

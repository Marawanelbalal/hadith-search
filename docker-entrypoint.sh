#!/bin/sh
set -e

DATA_DIR="/app/backend/data"

echo "=== Hadith Search Container ==="
echo "APP_MODE=${APP_MODE:-annotation}"
echo ""

# The app runs as an unprivileged user and must be able to write app.db on the volume.
if ! touch "$DATA_DIR/.write-test" 2>/dev/null; then
    echo "ERROR: $DATA_DIR is not writable by uid $(id -u)."
    echo "Volumes created by older (root) images need a one-time ownership fix, e.g.:"
    echo "  docker run --rm -v <volume>:/data alpine chown -R 10001:10001 /data"
    exit 1
fi
rm -f "$DATA_DIR/.write-test"

# The corpus provides narration text and book names for ingestion checks.
if [ ! -f "$DATA_DIR/hadiths.db" ]; then
    echo "WARNING: $DATA_DIR/hadiths.db is missing. Upload the corpus to the data volume;"
    echo "ingestion and hadith lookups fail until it is present."
    echo ""
fi

# For search/research modes, check for the retrieval indexes and embeddings
if [ "$APP_MODE" != "annotation" ]; then
    SEARCH_MISSING=""
    # Paths mirror backend/scripts/retrieval/loading.py.
    for f in english_embeddings.npy hadith_ids.npy \
             embeddings/qulbert/arabic_embeddings.npy embeddings/qulbert/hadith_ids.npy \
             embeddings/qulbert/metadata.json \
             english_inverted_index.pkl arabic_inverted_index.pkl document_lengths.pkl; do
        if [ ! -f "$DATA_DIR/$f" ]; then
            SEARCH_MISSING="$SEARCH_MISSING  - $f"
        fi
    done
    if [ -n "$SEARCH_MISSING" ]; then
        echo "WARNING: Missing search data files (needed for APP_MODE=$APP_MODE):"
        echo "$SEARCH_MISSING"
        echo ""
    fi
fi

# Migrations run before the app accepts traffic.
echo "Applying database migrations..."
(cd /app/backend && python manage.py migrate)

echo "Starting uvicorn..."
exec "$@"

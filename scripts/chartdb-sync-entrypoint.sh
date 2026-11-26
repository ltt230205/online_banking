#!/bin/sh
set -eu

# Keep the upstream application and add a one-time schema update on this local site.
index=/usr/share/nginx/html/index.html
if ! grep -q '/schema/chartdb-sync.js' "$index"; then
    sed -i '/<\/head>/i\        <script defer src="/schema/chartdb-sync.js"></script>' "$index"
fi

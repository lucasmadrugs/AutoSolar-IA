#!/usr/bin/env bash
set -euo pipefail
image="${1:?Informe a imagem local}"
# O banco de teste e os arquivos gerados morrem com o container.
cid=$(docker run -d --network none -e APP_ENV=test \
  -e DATABASE_URL=sqlite:////home/autosolar/smoke.db \
  -e ENTITLEMENT_HMAC_KEY="$(openssl rand -hex 32)" \
  -e ENTITLEMENT_HMAC_LEGACY_KEYS="test:$(openssl rand -hex 32)" \
  -e JWT_SECRET_KEY="$(openssl rand -hex 48)" "$image")
cleanup() {
  if [[ $? != 0 ]]; then docker logs "$cid"; fi
  docker container rm -f "$cid" >/dev/null
}
trap cleanup EXIT
docker exec "$cid" bash -ec '
  test "$(id -u)" -ne 0
  test -w "$HOME" && test -w /app/backend/private_storage && test -w /app/frontend/.next/cache
  curl --retry 90 --retry-connrefused --retry-delay 2 --max-time 5 -fsS http://127.0.0.1:3000/live
  test "$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:3000/health)" = 503
  # Provisionamento exclusivo do teste, fora do startup e sem rede.
  cd /app/backend
  test "$DATABASE_URL" = "sqlite:////home/autosolar/smoke.db"
  python -c "from app.core.database import init_db; init_db()"
  for route in health ready live; do
    curl --max-time 5 -fsS "http://127.0.0.1:3000/$route" |
      python -c "import json,sys; assert json.load(sys.stdin) == {\"status\": \"ok\"}"
  done
'
docker exec -i "$cid" python - <<'PY'
import os
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit

# docker exec herda a configuração inicial. O PID 1 é o Next após o exec do entrypoint.
keys = {"ENTITLEMENT_HMAC_KEY", "ENTITLEMENT_HMAC_LEGACY_KEYS"}
assert keys <= os.environ.keys()
next_names = {entry.split(b"=", 1)[0] for entry in Path("/proc/1/environ").read_bytes().split(b"\0")}
assert all(key.encode() not in next_names for key in keys)

# Teste o roteamento do Next já compilado, sem seguir redirects para fora do contêiner.
for source, destination in (
    ("/politica-de-privacidade", "/politica-de-dados"),
    ("/termos", "/termos-de-uso"),
):
    conn = HTTPConnection("127.0.0.1", 3000, timeout=10)
    conn.request("GET", source)
    response = conn.getresponse()
    assert response.status == 308 and urlsplit(response.getheader("Location")).path == destination
    conn.close()

from PIL import Image, ImageDraw, ImageFont
import pytesseract
from weasyprint import HTML

pdf = Path.home() / "smoke.pdf"
HTML(string="<h1>AutoSolar</h1>").write_pdf(pdf)
assert pdf.read_bytes().startswith(b"%PDF-")
img = Image.new("RGB", (520, 120), "white")
ImageDraw.Draw(img).text((16, 15), "SOLAR 123", font=ImageFont.truetype("DejaVuSans.ttf", 64), fill="black")
assert "SOLAR" in pytesseract.image_to_string(img, lang="por", config="--psm 7")
PY

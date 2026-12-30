#!/usr/bin/env bash
set -euo pipefail
image="${1:?Informe a imagem local}"
# O banco de teste e os arquivos gerados morrem com o container.
cid=$(docker run -d --network none -e APP_ENV=test \
  -e DATABASE_URL=sqlite:////home/autosolar/smoke.db \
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
  curl --max-time 5 -fsS http://127.0.0.1:3000/health |
    python -c "import json,sys; assert json.load(sys.stdin)[\"status\"] == \"ok\""
'
docker exec -i "$cid" python - <<'PY'
from pathlib import Path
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

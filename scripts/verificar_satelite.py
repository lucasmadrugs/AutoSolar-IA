"""Teste de navegador do mapa em Novo Projeto. Uso com Next local, Playwright, Chromium e Pillow.

python scripts/verificar_satelite.py 3000
A API e os provedores são simulados, sem cadastro real e sem tráfego externo.
"""

import sys
from io import BytesIO
from shutil import which
from urllib.parse import parse_qs, urlsplit

from PIL import Image
from playwright.sync_api import expect, sync_playwright

HOT = "global.imagery.hotosm.org"
ESA = "services.terrascope.be"
OSM = "tile.openstreetmap.org"


def png(color):
    buffer = BytesIO()
    Image.new("RGBA", (256, 256), color).save(buffer, format="PNG")
    return buffer.getvalue()


def main(port):
    base = f"http://127.0.0.1:{port}"
    images = {ESA: png("orange"), HOT: png("green"), OSM: png("gray")}
    clear = png((0, 0, 0, 0))
    errors = []
    requests = []
    failed = set()
    sample = {"source": "cep", "lat": -22.91, "lon": -47.06, "title": "Campinas"}

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname == "127.0.0.1":
            if not url.path.startswith("/api/"):
                return route.continue_()
            data = {
                "me": {"user": {"integrador_id": "demo", "nome_empresa": "Demo", "profile_complete": True}},
                "preview": {"matches": [sample], "warnings": [], "point": None},
                "context": {"rings": [], "labels": []},
                "concessionarias": {"items": [], "groups": [], "states": [], "total": 0, "states_covered": 0},
                "summary": {"total_projects": 0},
            }
            return route.fulfill(json=data.get(url.path.split("/")[-1], []))
        requests.append(url)
        if url.hostname not in images:
            errors.append("Host inesperado: " + str(url.hostname))
            return route.abort()
        if url.hostname in failed:
            return route.abort()
        return route.fulfill(
            body=images[url.hostname],
            content_type="image/png",
            headers={"Access-Control-Allow-Origin": "*", "Cache-Control": "no-store"},
        )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.context.add_cookies([{"name": "autosolar_access_token", "value": "fixture", "url": base}])
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", serve)
        page.goto(base + "/projetos/novo")
        page.locator("#installation-address").fill("Campinas - SP, CEP 13015-001")
        page.locator("summary").filter(has_text="Mapa da instalação").first.click()
        page.locator(".uc-pin").wait_for()

        def button(label):
            return page.get_by_role("button", name=label, exact=True)

        def satellite(text):
            button("Satélite e aéreas").click()
            page.get_by_text(text, exact=False).first.wait_for(timeout=14000)
            expect(button("Satélite e aéreas")).to_have_attribute("aria-pressed", "true")
            expect(page.locator(".uc-pin")).to_have_count(1)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            print(text, flush=True)

        satellite("OpenAerialMap no centro")
        assert any(r.hostname == HOT for r in requests)
        wms = next(r for r in requests if r.hostname == ESA)
        params = parse_qs(wms.query)
        assert params["LAYERS"] == ["WORLDCOVER_2021_S2_TCC"] and params["SRS"] == ["EPSG:3857"]
        assert params["REQUEST"] == ["GetMap"] and "BBOX" in params
        button("Ruas").click()
        failed.add(ESA)
        satellite("OpenAerialMap no centro")
        button("Ruas").click()
        failed.clear()
        images[HOT] = clear
        page.set_viewport_size({"width": 390, "height": 900})
        satellite("Sem cobertura aérea no centro")
        assert page.locator('img.leaflet-tile-loaded[src*="terrascope"]').count()
        button("Ruas").click()
        failed.add(HOT)
        satellite("Não foi possível carregar os detalhes aéreos")
        for _ in range(2):
            page.locator(".leaflet-control-zoom-out").click()
            page.wait_for_timeout(450)
        page.get_by_text("Aproxime para consultar", exact=False).first.wait_for()
        page.locator(".leaflet-control-zoom-in").click()
        page.get_by_text("Não foi possível carregar os detalhes aéreos", exact=False).first.wait_for()
        assert all(int(r.path.split("/")[1]) >= 14 for r in requests if r.hostname == HOT)
        button("Ruas").click()
        failed.add(ESA)
        button("Satélite e aéreas").click()
        page.get_by_text("Voltamos ao mapa de ruas", exact=False).first.wait_for()
        expect(button("Ruas")).to_have_attribute("aria-pressed", "true")
        failed.add(OSM)
        button("Satélite e aéreas").click()
        page.get_by_text("O satélite e as ruas não carregaram", exact=False).first.wait_for()
        expect(button("Offline")).to_have_attribute("aria-pressed", "true")
        expect(page.locator(".uc-pin")).to_have_count(1)
        external = page.get_by_role("link", name="Ver satélite no Google Maps").get_attribute("href")
        assert parse_qs(urlsplit(external).query)["center"] == ["-22.910000,-47.060000"]
        assert not any("13015" in r.geturl() or "Campinas" in r.geturl() for r in requests)
        assert not errors, errors
        print("Ruas e offline OK. Nenhum erro JS.")
        browser.close()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3000)

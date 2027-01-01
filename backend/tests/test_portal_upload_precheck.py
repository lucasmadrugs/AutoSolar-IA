"""Item 169: pré-checagem de upload por portal (avisos nomeados, sem inventar regra)."""
from app.services.portal_upload_precheck import precheck_portal_upload


def codes(result):
    return [w["code"] for w in result["warnings"]]


def test_cemig_acima_de_20mb_avisa_com_fonte():
    result = precheck_portal_upload(
        "Cemig Distribuição S.A.",
        [{"filename": "01_Formulario.pdf", "size_bytes": 21 * 1024 * 1024}],
    )
    assert result["known_limit_bytes"] == 20 * 1024 * 1024
    assert "PORTAL_TAMANHO_ACIMA_DO_LIMITE" in codes(result)
    assert "PORTAL_LIMITE_NAO_CONFIRMADO" not in codes(result)


def test_sem_limite_registrado_nao_inventa_regra():
    result = precheck_portal_upload(
        "Energisa Sul-Sudeste",
        [{"filename": "01_Formulario.pdf", "size_bytes": 50 * 1024 * 1024}],
    )
    assert result["known_limit_bytes"] is None
    assert codes(result) == ["PORTAL_LIMITE_NAO_CONFIRMADO"]


def test_formato_nome_e_vazio():
    result = precheck_portal_upload(
        "Cemig",
        [
            {"filename": "Memorial descritivo ção.exe", "size_bytes": 10},
            {"filename": "02_Vazio.pdf", "size_bytes": 0},
        ],
    )
    found = codes(result)
    assert "PORTAL_FORMATO_CONFERIR" in found
    assert "PORTAL_NOME_CARACTERES" in found
    assert "PORTAL_ARQUIVO_VAZIO" in found


def test_ordem_duplicada_lacuna_e_sem_prefixo():
    result = precheck_portal_upload(
        "Cemig",
        [
            {"filename": "00_Manifesto.json", "size_bytes": 10},
            {"filename": "02_Unifilar.pdf", "size_bytes": 10},
            {"filename": "02_Memorial.pdf", "size_bytes": 10},
            {"filename": "ART.pdf", "size_bytes": 10},
        ],
    )
    found = codes(result)
    assert "PORTAL_ORDEM_DUPLICADA" in found
    assert "PORTAL_ORDEM_COM_LACUNA" in found
    assert "PORTAL_SEM_PREFIXO_ORDEM" in found


def test_nome_duplicado_e_pacote_limpo():
    dup = precheck_portal_upload(
        "Cemig",
        [
            {"filename": "01_A.pdf", "size_bytes": 10},
            {"filename": "01_a.pdf", "size_bytes": 10},
        ],
    )
    assert "PORTAL_NOME_DUPLICADO" in codes(dup)

    clean = precheck_portal_upload(
        "Cemig",
        [
            {"filename": "00_Manifesto_Dossie.json", "size_bytes": 10},
            {"filename": "01_Formulario.pdf", "size_bytes": 10},
            {"filename": "Anexos/02_Unifilar.dxf", "size_bytes": 10},
        ],
    )
    assert clean["ok"] is True
    assert clean["warnings"] == []
    assert clean["files_checked"] == 3

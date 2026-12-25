"""Contract tests do manifesto declarativo — executados contra TODOS os módulos registrados."""
from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest

from app.services.concessionarias_rules import CONCESSIONARIAS_CAD_RULES, get_utility_diagram_models
from app.services.utility_modules import MODULES, module_for
from app.services.utility_modules.manifest import (
    ManifestoModulo,
    avaliar_aplicabilidade,
)


def test_every_registered_module_exposes_valid_declarative_manifest():
    assert len(MODULES) >= 1
    seen_ids: set[str] = set()
    for module in MODULES:
        manifest = module.get_manifest()
        assert isinstance(manifest, ManifestoModulo)
        assert manifest.identidade.id not in seen_ids
        seen_ids.add(manifest.identidade.id)

        # Identidade e evidências
        assert manifest.identidade.grupo
        assert manifest.identidade.distribuidoras
        assert manifest.identidade.normas
        assert manifest.identidade.fontes
        assert manifest.identidade.promessa_honesta
        for norma in manifest.identidade.normas:
            assert norma.codigo and norma.evidencia

        # Escopo declarado
        assert manifest.escopo.ligacoes_suportadas
        assert manifest.escopo.potencia_max_kw > 0
        assert manifest.escopo.topologias_suportadas
        assert manifest.escopo.fora_de_escopo

        # Subetapas, campos e documentos referenciados consistentemente
        campo_ids = {c.id for c in manifest.campos}
        doc_ids = {d.id for d in manifest.documentos}
        assert len(campo_ids) == len(manifest.campos), f"Campos duplicados em {manifest.identidade.id}"
        assert len(doc_ids) == len(manifest.documentos), f"Documentos duplicados em {manifest.identidade.id}"
        assert manifest.subetapas, f"Módulo {manifest.identidade.id} sem subetapas"

        ordens = [s.ordem for s in manifest.subetapas]
        assert ordens == sorted(ordens) and len(set(ordens)) == len(ordens)
        for sub in manifest.subetapas:
            assert sub.titulo and sub.descricao and sub.quando_se_aplica
            for cid in sub.campos_ids:
                assert cid in campo_ids, f"Subetapa {sub.id} referencia campo inexistente {cid}"
            for did in sub.documentos_ids:
                assert did in doc_ids, f"Subetapa {sub.id} referencia documento inexistente {did}"

        # Todo documento sem template oficial deve declarar explicitamente a ausência ou origem externa
        for doc in manifest.documentos:
            assert doc.nome_oficial and doc.nome_arquivo_saida and doc.norma_ref
            if doc.status_template == "oficial_preenchido":
                assert doc.template_oficial is not None
                assert doc.template_oficial.hash_sha256
            else:
                assert doc.declaracao_ausencia, (
                    f"Documento {doc.id} em {manifest.identidade.id} sem template oficial deve declarar ausência"
                )

        # Validações sempre citam norma e destino na Revisão final
        assert manifest.validacoes
        for val in manifest.validacoes:
            assert val.norma_ref
            assert val.etapa_destino in {
                "cliente_uc",
                "equipamentos",
                "rt_art",
                "documentos_concessionaria",
                "diagramas",
                "revisao_final",
            }

        # Diagramas e protocolo
        assert manifest.diagramas.tipos_exigidos
        assert manifest.diagramas.placa_advertencia.texto
        assert manifest.protocolo.canal_portal
        assert manifest.protocolo.passos_externos_integrador
        assert manifest.protocolo.procuracao_regra

        # Lookup por chave e sigla
        for key, sigla in manifest.identidade.distribuidoras.items():
            assert module_for(key) is module
            assert module_for(sigla) is module


def test_modules_do_not_import_rules_from_other_utility_modules():
    """Regra de um grupo nunca é importada de outro módulo de concessionária."""
    module_names = {Path(inspect.getfile(m)).stem for m in MODULES}
    for module in MODULES:
        src_path = Path(inspect.getfile(module))
        own_name = src_path.stem
        tree = ast.parse(src_path.read_text(encoding="utf-8"))
        other_modules = module_names - {own_name}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                target = (node.module or "").split(".")[-1]
                assert target not in other_modules, f"{own_name} importa {target}"
                for alias in node.names:
                    assert alias.name not in other_modules, f"{own_name} importa {alias.name}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[-1] not in other_modules


def test_applicability_evaluator_supports_core_predicates():
    ctx = {
        "inverter_power_kw": 12.0,
        "connection_type": "Trifásico",
        "inverter_phase": "Monofásico",
        "remote_self_consumption": True,
        "beneficiaries_count": 2,
        "applicant_is_holder": False,
        "subgroup": "Grupo B — Baixa Tensão",
        "zero_grid": False,
    }
    assert avaliar_aplicabilidade("sempre", ctx) is True
    assert avaliar_aplicabilidade("potencia_gt_10", ctx) is True
    assert avaliar_aplicabilidade("potencia_lte_10", ctx) is False
    assert avaliar_aplicabilidade("tem_beneficiarias_ou_rateio", ctx) is True
    assert avaliar_aplicabilidade("solicitante_diferente_titular", ctx) is True
    assert avaliar_aplicabilidade("inversor_mono_em_trifasico", ctx) is True
    assert avaliar_aplicabilidade("grupo_a", ctx) is False
    assert avaliar_aplicabilidade("zero_grid", ctx) is False

    ctx_local = {**ctx, "remote_self_consumption": False, "beneficiaries_count": 0, "applicant_is_holder": True}
    assert avaliar_aplicabilidade("tem_beneficiarias_ou_rateio", ctx_local) is False
    assert avaliar_aplicabilidade("solicitante_diferente_titular", ctx_local) is False


def test_no_inflated_carimbo_oficial_without_approved_validation():
    """Nunca rotular 'Carimbo Oficial' para distribuidoras sem reprodução oficial validada."""
    for rule in CONCESSIONARIAS_CAD_RULES.values():
        models = get_utility_diagram_models(rule)
        for model in models:
            assert "Carimbo Oficial" not in model.title
            assert "Carimbo Oficial" not in model.recommended_for
            assert "Carimbo Oficial" not in model.utility_specific_notes
            for elem in model.required_elements:
                assert "Carimbo Oficial" not in elem, (
                    f"Promessa inflada 'Carimbo Oficial' encontrada em {rule.utility_key}: {elem}"
                )


def test_documents_only_edit_extra_fields_and_all_editable_selects_have_options():
    from app.services.utility_modules import build_generic_fallback_manifest

    for manifest in [build_generic_fallback_manifest(None), *(m.get_manifest() for m in MODULES)]:
        for field in manifest.campos:
            context = (manifest.identidade.id, field.id)
            if field.canonico:
                assert not field.editavel, context
            if field.tipo == "select" and field.editavel:
                values = [opt.valor.strip() for opt in field.opcoes]
                assert values and all(values) and len(values) == len(set(values)), context

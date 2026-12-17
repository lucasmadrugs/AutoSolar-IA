# Fila de Download Manual — Normas & Modelos das 66 Concessionárias

**Atualizado em:** `2026-12-17 21:28 UTC`  
**Como usar:** Baixe o arquivo oficial no portal da concessionária e solte-o na pasta exata indicada (`storage/normas_brutas/{slug}/`). Depois execute:

```bash
backend/.venv/bin/python scripts/baixar_normas_publicas.py --apenas-escanear
```

---

## Resumo da Fila Manual

| Indicador | Quantidade |
| --- | ---: |
| Concessionárias com pelo menos 1 item pendente na fila manual | **66 / 66** |
| Total de itens na fila manual | **329** |
| Concessionárias com >= 1 PDF válido já salvo no disco | **28 / 66** |
| Arquivos válidos no disco (total / únicos por SHA-256) | **78** / **40** |

### Distribuição por Motivo

| Código do Motivo | Descrição | Itens |
| --- | --- | ---: |
| `apenas_link_portal_sem_pdf` | Apenas página/portal oficial (sem link direto do arquivo) | **135** |
| `sem_url_cadastrada` | Sem URL cadastrada (upload manual obrigatório) | **106** |
| `bloqueio_403_ou_waf` | Bloqueio HTTP 403 / WAF no servidor da concessionária | **60** |
| `bloqueio_cloudflare_captcha` | Bloqueio Cloudflare / CAPTCHA / anti-bot | **17** |
| `link_quebrado_404` | Link quebrado (HTTP 404 / 410) | **5** |
| `erro_http` | Erro HTTP do servidor remoto | **5** |
| `pagina_html_nao_binario` | Resposta HTML disfarçada de arquivo (não é binário válido) | **1** |

---

## Celesc-DIS — Celesc Distribuição S.A. (`SC`)

- **Grupo:** Celesc · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/celesc-dis/`
- **Página oficial / Portal:** https://www.celesc.com.br/geracao-distribuida
- **Canal técnico:** Portal Autenticado Conecte Celesc / PEPWeb (conecte.celesc.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Instrução Normativa Celesc I-432.0004 — Micro e Minigeração Distribuída (`I-432.0004`) | `sem_url_cadastrada` | [Abrir página/link](https://www.celesc.com.br/geracao-distribuida) |
| Padrão de Entrada | Normas Celesc I-321.0001 / E-321.0001 — Padrão de Entrada em Baixa Tensão (220/380V) (`I-321.0001 / E-321.0001`) | `sem_url_cadastrada` | [Abrir página/link](https://www.celesc.com.br/geracao-distribuida) |
| Memorial Descritivo | Modelo de Memorial Descritivo Celesc (PEPWeb / I-432.0004) (`I-432.0004 · Memorial`) | `sem_url_cadastrada` | [Abrir página/link](https://www.celesc.com.br/geracao-distribuida) |
| Formulários | Formulário de Solicitação de Acesso Celesc (PEPWeb / Conecte Celesc) (`I-432.0004 · PEPWeb`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://conecte.celesc.com.br) |
| Procuração | Procuração do Titular da UC — Protocolo PEPWeb Celesc (`I-432.0004 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.celesc.com.br/geracao-distribuida) |
| CAD / Unifilar | Padrão de Diagrama Unifilar Celesc (I-432.0004 · 220/380V) (`I-432.0004 · E-321.0001`) | `sem_url_cadastrada` | [Abrir página/link](https://www.celesc.com.br/geracao-distribuida) |
| Termos & Vistoria | Termos de Rateio, Ciência de Inversão de Fluxo e Vistoria Celesc (`I-432.0004 · Vistoria`) | `sem_url_cadastrada` | [Abrir página/link](https://www.celesc.com.br/geracao-distribuida) |

## CFLO / Bragança (Ref.) — Concessionárias Municipais / Padrão Nacional ANEEL (Genérico) (`SP, MG, PR, SC, RS, GO, BA, SE, ES, MS, MT, RJ`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cflo-energisa/`
- **Página oficial / Portal:** https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida
- **Canal técnico:** Portal GD da Concessionária Local (https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Referência Padrão Nacional ANEEL (REN 1.000/1.059 · PRODIST Mód. 3) (`PRODIST Mód. 3 / ABNT NBR 16690`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| Padrão de Entrada | Norma de Fornecimento / Padrão de Entrada BT — CFLO / Bragança (Ref.) (`Padrão BT CFLO / Bragança (Ref.)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — CFLO / Bragança (Ref.) (`Memorial CFLO / Bragança (Ref.)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — CFLO / Bragança (Ref.) (`Formulário GD CFLO / Bragança (Ref.)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| Procuração | Procuração do Titular da UC — CFLO / Bragança (Ref.) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — CFLO / Bragança (Ref.) (`ABNT NBR 16690 · CFLO / Bragança (Ref.)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — CFLO / Bragança (Ref.) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.gov.br/aneel/pt-br/assuntos/geracao-distribuida) |

## CHESP (Ceres/GO) — CHESP — Cia. Hidroelétrica São Patrício (GO) (`GO`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/chesp/`
- **Página oficial / Portal:** https://chesp.com.br/
- **Canal técnico:** Portal CHESP — Ceres/GO (chesp.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Portal Oficial Geração Distribuída — CHESP (Ceres/GO) (`GD CHESP`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://chesp.com.br/) |
| Padrão de Entrada | Padrão de Entrada BT CHESP (220/380V · GO) (`Padrão BT CHESP`) | `sem_url_cadastrada` | [Abrir página/link](https://chesp.com.br/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — CHESP (Ceres/GO) (`Memorial CHESP (Ceres/GO)`) | `sem_url_cadastrada` | [Abrir página/link](https://chesp.com.br/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — CHESP (Ceres/GO) (`Formulário GD CHESP (Ceres/GO)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://chesp.com.br/) |
| Procuração | Procuração do Titular da UC — CHESP (Ceres/GO) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://chesp.com.br/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — CHESP (Ceres/GO) (`ABNT NBR 16690 · CHESP (Ceres/GO)`) | `sem_url_cadastrada` | [Abrir página/link](https://chesp.com.br/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — CHESP (Ceres/GO) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://chesp.com.br/) |

## Cocel (Campo Largo) — Cocel — Cia. Campolarguense de Energia (PR) (`PR`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cocel/`
- **Página oficial / Portal:** https://www.cocel.com.br/
- **Canal técnico:** Portal Digital Cocel — Campo Largo/PR (cocel.com.br · Informações Técnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Técnica de Micro e Minigeração — Cocel (Campo Largo/PR) (`NTC Cocel (Ref. NTC 905200)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cocel.com.br/) |
| Padrão de Entrada | Norma de Fornecimento BT Cocel (Campo Largo/PR) (`Padrão BT Cocel`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cocel.com.br/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Cocel (Campo Largo) (`Memorial Cocel (Campo Largo)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cocel.com.br/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Cocel (Campo Largo) (`Formulário GD Cocel (Campo Largo)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cocel.com.br/) |
| Procuração | Procuração do Titular da UC — Cocel (Campo Largo) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cocel.com.br/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Cocel (Campo Largo) (`ABNT NBR 16690 · Cocel (Campo Largo)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cocel.com.br/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Cocel (Campo Largo) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cocel.com.br/) |

## CooperAliança — CooperAliança — Cooperativa Aliança (Içara/SC) (`SC`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cooperalianca/`
- **Página oficial / Portal:** https://www.cooperalianca.com.br/
- **Canal técnico:** Portal CooperAliança (FECOERUSC)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar, Termos & Vistoria | Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CooperAliança) (`FECO-G-03`) | `erro_http` (HTTP 415) | [Abrir página/link](https://www.cooperalianca.com.br/downloads/515) |
| Padrão de Entrada | Norma FECO-D-04 — Fornecimento em Tensão Secundária BT (CooperAliança) (`FECO-D-04`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cooperalianca.com.br/) |
| Formulários | Formulários de Solicitação de Orçamento de Conexão (CooperAliança) (`FECO-G-03 · Formulários`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cooperalianca.com.br/) |
| Procuração | Procuração do Titular / Associado (CooperAliança) (`FECO-G-03 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cooperalianca.com.br/) |

## Demei (Ijuí) — DEMEI — Depto. Municipal de Energia de Ijuí (RS) (`RS`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/demei/`
- **Página oficial / Portal:** https://www.demei.com.br/pagina/view/9
- **Canal técnico:** E-mail técnico oficial: projetos@demei.com.br · Portal demei.com.br/pagina/view/9

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Instrução Técnica ITD-07 + Pacote Mini e Microgeração (14 arquivos) — DEMEI Ijuí (`ITD-07 DEMEI`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.demei.com.br/pagina/view/9) |
| Padrão de Entrada | RIC — Regulamento de Instalações Consumidoras DEMEI (Ijuí/RS) (`RIC DEMEI`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.demei.com.br/pagina/view/9) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Demei (Ijuí) (`Memorial Demei (Ijuí)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.demei.com.br/pagina/view/9) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Demei (Ijuí) (`Formulário GD Demei (Ijuí)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.demei.com.br/pagina/view/9) |
| Procuração | Procuração do Titular da UC — Demei (Ijuí) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.demei.com.br/pagina/view/9) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Demei (Ijuí) (`ABNT NBR 16690 · Demei (Ijuí)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.demei.com.br/pagina/view/9) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Demei (Ijuí) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.demei.com.br/pagina/view/9) |

## DMED (Poços de Caldas) — DME Distribuição S.A. — Poços de Caldas (MG) (`MG`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/dmed/`
- **Página oficial / Portal:** https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/
- **Canal técnico:** Portal DMED Poços de Caldas (dme-pc.com.br/atendimento/micro-mini-geracao-distribuida)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Oficial NT 07-05-020 (v05) — Micro e Minigeração DMED Poços de Caldas (`NT 07-05-020`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |
| Padrão de Entrada | Padrão de Entrada BT DMED (Referência ND-5.1 / Normas DMED) (`Padrão BT DMED`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — DMED (Poços de Caldas) (`Memorial DMED (Poços de Caldas)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — DMED (Poços de Caldas) (`Formulário GD DMED (Poços de Caldas)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |
| Procuração | Procuração do Titular da UC — DMED (Poços de Caldas) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — DMED (Poços de Caldas) (`ABNT NBR 16690 · DMED (Poços de Caldas)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — DMED (Poços de Caldas) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.dme-pc.com.br/atendimento/micro-mini-geracao-distribuida/) |

## EFLUL (Urussanga) — EFLUL — Empresa Força e Luz de Urussanga Ltda. (SC) (`SC`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/eflul/`
- **Página oficial / Portal:** http://www.eflul.com.br/geracao-distribuida
- **Canal técnico:** Portal GD EFLUL Urussanga/SC (eflul.com.br/geracao-distribuida)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Página Oficial Geração Distribuída — EFLUL (Urussanga/SC) (`GD EFLUL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](http://www.eflul.com.br/geracao-distribuida) |
| Padrão de Entrada | Padrão de Entrada BT EFLUL (220/380V · Ref. SC) (`Padrão BT EFLUL`) | `sem_url_cadastrada` | [Abrir página/link](http://www.eflul.com.br/geracao-distribuida) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — EFLUL (Urussanga) (`Memorial EFLUL (Urussanga)`) | `sem_url_cadastrada` | [Abrir página/link](http://www.eflul.com.br/geracao-distribuida) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — EFLUL (Urussanga) (`Formulário GD EFLUL (Urussanga)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](http://www.eflul.com.br/geracao-distribuida) |
| Procuração | Procuração do Titular da UC — EFLUL (Urussanga) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](http://www.eflul.com.br/geracao-distribuida) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — EFLUL (Urussanga) (`ABNT NBR 16690 · EFLUL (Urussanga)`) | `sem_url_cadastrada` | [Abrir página/link](http://www.eflul.com.br/geracao-distribuida) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — EFLUL (Urussanga) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](http://www.eflul.com.br/geracao-distribuida) |

## Forcel (Coronel Vivida) — Forcel — Força e Luz Coronel Vivida Ltda. (PR) (`PR`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/forcel/`
- **Página oficial / Portal:** https://www.forcel.com.br/
- **Canal técnico:** Portal GD Forcel (https://www.forcel.com.br/)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Técnica de Micro e Minigeração Distribuída — Forcel (Coronel Vivida) (`NTC-GD Forcel / Ref. NTC 905200`) | `sem_url_cadastrada` | [Abrir página/link](https://www.forcel.com.br/) |
| Padrão de Entrada | Norma de Fornecimento / Padrão de Entrada BT — Forcel (Coronel Vivida) (`Padrão BT Forcel (Coronel Vivida)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.forcel.com.br/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Forcel (Coronel Vivida) (`Memorial Forcel (Coronel Vivida)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.forcel.com.br/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Forcel (Coronel Vivida) (`Formulário GD Forcel (Coronel Vivida)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.forcel.com.br/) |
| Procuração | Procuração do Titular da UC — Forcel (Coronel Vivida) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.forcel.com.br/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Forcel (Coronel Vivida) (`ABNT NBR 16690 · Forcel (Coronel Vivida)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.forcel.com.br/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Forcel (Coronel Vivida) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.forcel.com.br/) |

## Ienergia — Ienergia — Empresa Força e Luz de Igrejinha / Ienergia (SC) (`SC`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/ienergia/`
- **Página oficial / Portal:** https://www.ienergia.com.br/
- **Canal técnico:** Portal GD Ienergia (https://www.ienergia.com.br/)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Técnica de Micro e Minigeração Distribuída — Ienergia (`NT-GD Ienergia / Ref. Celesc`) | `sem_url_cadastrada` | [Abrir página/link](https://www.ienergia.com.br/) |
| Padrão de Entrada | Norma de Fornecimento / Padrão de Entrada BT — Ienergia (`Padrão BT Ienergia`) | `sem_url_cadastrada` | [Abrir página/link](https://www.ienergia.com.br/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Ienergia (`Memorial Ienergia`) | `sem_url_cadastrada` | [Abrir página/link](https://www.ienergia.com.br/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Ienergia (`Formulário GD Ienergia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.ienergia.com.br/) |
| Procuração | Procuração do Titular da UC — Ienergia (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.ienergia.com.br/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Ienergia (`ABNT NBR 16690 · Ienergia`) | `sem_url_cadastrada` | [Abrir página/link](https://www.ienergia.com.br/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Ienergia (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.ienergia.com.br/) |

## Mux Energia — Muxfeldt Marin & Cia. Ltda. — Mux Energia (RS) (`RS`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/mux-energia/`
- **Página oficial / Portal:** https://www.muxenergia.com.br/pagina.php?p=54
- **Canal técnico:** Portal Mux Energia (muxenergia.com.br) · Tel: 0800 051 8687

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Técnica de Geração Distribuída — Mux Energia (RS) (`Norma GD Mux Energia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.muxenergia.com.br/pagina.php?p=54) |
| Padrão de Entrada | RIC — Regulamento de Instalações Consumidoras Mux Energia (RS) (`RIC Mux Energia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.muxenergia.com.br/pagina.php?p=54) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Mux Energia (`Memorial Mux Energia`) | `sem_url_cadastrada` | [Abrir página/link](https://www.muxenergia.com.br/pagina.php?p=54) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Mux Energia (`Formulário GD Mux Energia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.muxenergia.com.br/pagina.php?p=54) |
| Procuração | Procuração do Titular da UC — Mux Energia (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.muxenergia.com.br/pagina.php?p=54) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Mux Energia (`ABNT NBR 16690 · Mux Energia`) | `sem_url_cadastrada` | [Abrir página/link](https://www.muxenergia.com.br/pagina.php?p=54) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Mux Energia (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.muxenergia.com.br/pagina.php?p=54) |

## Sulgipe — Sulgipe — Cia. Sul Sergipana de Eletricidade (`SE, BA`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/sulgipe/`
- **Página oficial / Portal:** https://www.sulgipe.com.br/
- **Canal técnico:** Portal de Serviços Sulgipe (https://www.sulgipe.com.br/)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Técnica de Micro e Minigeração Distribuída — Sulgipe (`NTD-GD Sulgipe / ABNT NBR 16690`) | `sem_url_cadastrada` | [Abrir página/link](https://www.sulgipe.com.br/) |
| Padrão de Entrada | Norma de Fornecimento / Padrão de Entrada BT — Sulgipe (`Padrão BT Sulgipe`) | `sem_url_cadastrada` | [Abrir página/link](https://www.sulgipe.com.br/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Sulgipe (`Memorial Sulgipe`) | `sem_url_cadastrada` | [Abrir página/link](https://www.sulgipe.com.br/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Sulgipe (`Formulário GD Sulgipe`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.sulgipe.com.br/) |
| Procuração | Procuração do Titular da UC — Sulgipe (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.sulgipe.com.br/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Sulgipe (`ABNT NBR 16690 · Sulgipe`) | `sem_url_cadastrada` | [Abrir página/link](https://www.sulgipe.com.br/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Sulgipe (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.sulgipe.com.br/) |

## CERCOS (SE) — CERCOS — Cooperativa de Eletrificação e Desenvolvimento Rural Centro Sul de Sergipe (`SE`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cercos/`
- **Página oficial / Portal:** https://cercos.coop.br/avisos/geracao-distribuida/5/
- **Canal técnico:** Portal CERCOS Sergipe (cercos.coop.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Portal Oficial Geração Distribuída — CERCOS (Sergipe) (`GD CERCOS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://cercos.coop.br/avisos/geracao-distribuida/5/) |
| Padrão de Entrada | Padrão de Entrada BT CERCOS (SE) (`Padrão BT CERCOS`) | `sem_url_cadastrada` | [Abrir página/link](https://cercos.coop.br/avisos/geracao-distribuida/5/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — CERCOS (SE) (`Memorial CERCOS (SE)`) | `sem_url_cadastrada` | [Abrir página/link](https://cercos.coop.br/avisos/geracao-distribuida/5/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — CERCOS (SE) (`Formulário GD CERCOS (SE)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://cercos.coop.br/avisos/geracao-distribuida/5/) |
| Procuração | Procuração do Titular da UC — CERCOS (SE) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://cercos.coop.br/avisos/geracao-distribuida/5/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — CERCOS (SE) (`ABNT NBR 16690 · CERCOS (SE)`) | `sem_url_cadastrada` | [Abrir página/link](https://cercos.coop.br/avisos/geracao-distribuida/5/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — CERCOS (SE) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://cercos.coop.br/avisos/geracao-distribuida/5/) |

## CERMOFUL (SC) — CERMOFUL Energia — Cooperativa Fumacense de Eletricidade (SC) (`SC`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cermoful/`
- **Página oficial / Portal:** https://www.cermoful.coop.br/normas-tecnicas
- **Canal técnico:** Portal CERMOFUL (SC) (FECOERUSC) · cermoful@cermoful.coop.br

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar, Termos & Vistoria | Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CERMOFUL (SC)) (`FECO-G-03`) | `erro_http` (HTTP 415) | [Abrir página/link](https://www.cooperalianca.com.br/downloads/515) |
| Padrão de Entrada | Norma FECO-D-04 — Fornecimento em Tensão Secundária BT (CERMOFUL (SC)) (`FECO-D-04`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cermoful.coop.br/normas-tecnicas) |
| Formulários | Formulários de Solicitação de Orçamento de Conexão (CERMOFUL (SC)) (`FECO-G-03 · Formulários`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://cermoful.coop.br/geracao-distribuida) |
| Procuração | Procuração do Titular / Associado (CERMOFUL (SC)) (`FECO-G-03 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cermoful.coop.br/normas-tecnicas) |

## CERRP (SP) — CERRP — Cooperativa de Eletrificação Rural da Região de Promissão (SP) (`SP`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cerrp/`
- **Página oficial / Portal:** https://www.cerrp.com.br/micro-e-minigeracao
- **Canal técnico:** Portal Micro e Minigeração CERRP (cerrp.com.br/micro-e-minigeracao)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Técnica de Micro e Minigeração & Inversão de Fluxo — CERRP (Promissão/SP) (`Norma GD CERRP`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerrp.com.br/micro-e-minigeracao) |
| Padrão de Entrada | Padrão de Entrada BT CERRP (SP) (`Padrão BT CERRP`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerrp.com.br/micro-e-minigeracao) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — CERRP (SP) (`Memorial CERRP (SP)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cerrp.com.br/micro-e-minigeracao) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — CERRP (SP) (`Formulário GD CERRP (SP)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerrp.com.br/micro-e-minigeracao) |
| Procuração | Procuração do Titular da UC — CERRP (SP) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cerrp.com.br/micro-e-minigeracao) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — CERRP (SP) (`ABNT NBR 16690 · CERRP (SP)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cerrp.com.br/micro-e-minigeracao) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — CERRP (SP) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerrp.com.br/micro-e-minigeracao) |

## CERSUL (SC) — CERSUL — Cooperativa de Distribuição de Energia Elétrica do Sul (SC) (`SC`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cersul/`
- **Página oficial / Portal:** https://www.cersul.com.br/biblioteca
- **Canal técnico:** Portal CERSUL (SC) (FECOERUSC)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar, Termos & Vistoria | Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CERSUL (SC)) (`FECO-G-03`) | `erro_http` (HTTP 415) | [Abrir página/link](https://www.cooperalianca.com.br/downloads/515) |
| Padrão de Entrada | Norma FECO-D-04 — Fornecimento em Tensão Secundária BT (CERSUL (SC)) (`FECO-D-04`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cersul.com.br/biblioteca) |
| Formulários | Formulários de Solicitação de Orçamento de Conexão (CERSUL (SC)) (`FECO-G-03 · Formulários`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cersul.com.br/biblioteca) |
| Procuração | Procuração do Titular / Associado (CERSUL (SC)) (`FECO-G-03 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cersul.com.br/biblioteca) |

## COOPERA (SC) — COOPERA — Cooperativa Pioneira de Eletrificação (Forquilhinha/SC) (`SC`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/coopera/`
- **Página oficial / Portal:** https://www.coopera.com.br/normas-tecnicas
- **Canal técnico:** Portal COOPERA (SC) (FECOERUSC) · Sistema P3 obrigatório

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar, Termos & Vistoria | Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (COOPERA (SC)) (`FECO-G-03`) | `erro_http` (HTTP 415) | [Abrir página/link](https://www.cooperalianca.com.br/downloads/515) |
| Padrão de Entrada | Norma FECO-D-04 — Fornecimento em Tensão Secundária BT (COOPERA (SC)) (`FECO-D-04`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.coopera.com.br/normas-tecnicas) |
| Formulários | Formulários de Solicitação de Orçamento de Conexão (COOPERA (SC)) (`FECO-G-03 · Formulários`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.coopera.com.br/geracao-distribuida) |
| Procuração | Procuração do Titular / Associado (COOPERA (SC)) (`FECO-G-03 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.coopera.com.br/normas-tecnicas) |

## CPFL Paulista — CPFL Paulista — Cia. Paulista de Força e Luz (`SP`)

- **Grupo:** Grupo CPFL Energia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cpfl-paulista/`
- **Página oficial / Portal:** https://www.cpfl.com.br/normas-tecnicas
- **Canal técnico:** Portal Projetos Particulares · Rateio/GD: comercialgd@cpfl.com.br

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Oficial GED-15303 — Micro e Minigeração Distribuída (CPFL Paulista) (`GED-15303`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) |
| Padrão de Entrada | Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT) (`GED-13`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) |
| Memorial Descritivo, CAD / Unifilar | Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD) (`GED-15303 · Cartilha GD`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) |
| Formulários | Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL) (`GED-15303 · Anexos E / F / G`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cpfl.com.br/mini-e-microgeracao) |
| Procuração | Procuração do Titular da UC (PF / PJ — Regras Cartilha GD CPFL) (`Cartilha GD CPFL · GED-15303`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cpfl.com.br/normas-tecnicas) |
| Termos & Vistoria | Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A (`GED-15303 · Zero Grid / LPI / Art. 73-A`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) |

## CPFL Piratininga — CPFL Piratininga — Cia. Piratininga de Força e Luz (`SP`)

- **Grupo:** Grupo CPFL Energia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cpfl-piratininga/`
- **Página oficial / Portal:** https://www.cpfl.com.br/normas-tecnicas
- **Canal técnico:** Portal Projetos Particulares · Rateio/GD: anexogpira@cpfl.com.br

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Oficial GED-15303 — Micro e Minigeração Distribuída (CPFL Piratininga) (`GED-15303`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) |
| Padrão de Entrada | Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT) (`GED-13`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) |
| Memorial Descritivo, CAD / Unifilar | Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD) (`GED-15303 · Cartilha GD`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) |
| Formulários | Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL) (`GED-15303 · Anexos E / F / G`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cpfl.com.br/mini-e-microgeracao) |
| Procuração | Procuração do Titular da UC (PF / PJ — Regras Cartilha GD CPFL) (`Cartilha GD CPFL · GED-15303`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cpfl.com.br/normas-tecnicas) |
| Termos & Vistoria | Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A (`GED-15303 · Zero Grid / LPI / Art. 73-A`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) |

## CPFL Santa Cruz — CPFL Santa Cruz — Cia. Luz e Força Santa Cruz (`SP, PR, MG`)

- **Grupo:** Grupo CPFL Energia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cpfl-santa-cruz/`
- **Página oficial / Portal:** https://www.cpfl.com.br/normas-tecnicas
- **Canal técnico:** Portal Projetos Particulares · Rateio/GD: anexogsanta@cpfl.com.br

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Oficial GED-15303 — Micro e Minigeração Distribuída (CPFL Santa Cruz) (`GED-15303`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) |
| Padrão de Entrada | Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT) (`GED-13`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) |
| Memorial Descritivo, CAD / Unifilar | Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD) (`GED-15303 · Cartilha GD`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) |
| Formulários | Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL) (`GED-15303 · Anexos E / F / G`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cpfl.com.br/mini-e-microgeracao) |
| Procuração | Procuração do Titular da UC (PF / PJ — Regras Cartilha GD CPFL) (`Cartilha GD CPFL · GED-15303`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cpfl.com.br/normas-tecnicas) |
| Termos & Vistoria | Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A (`GED-15303 · Zero Grid / LPI / Art. 73-A`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) |

## RGE Sul — RGE Sul Distribuidora de Energia S.A. (Grupo CPFL) (`RS`)

- **Grupo:** Grupo CPFL Energia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/rge-sul/`
- **Página oficial / Portal:** https://rge-rs.com.br/normas-tecnicas
- **Canal técnico:** Portal Projetos Particulares · Rateio/GD: microgeracaorge@cpfl.com.br

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Oficial GED-15303 — Micro e Minigeração Distribuída (RGE Sul) (`GED-15303`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2021-12/GED-15303.pdf) |
| Padrão de Entrada | Norma GED-13 — Fornecimento em Tensão Secundária de Distribuição (BT) (`GED-13`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/ligacao-nova/GED-13.pdf) |
| Memorial Descritivo, CAD / Unifilar | Memorial Descritivo Técnico Integrado (Diretrizes GED-15303 / Cartilha GD) (`GED-15303 · Cartilha GD`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2024-10/CARTILHA%20GD%20CPFL.pdf) |
| Formulários | Formulários Oficiais GED-15303 — Anexos E, F, G.1 e G.2 (Central CPFL) (`GED-15303 · Anexos E / F / G`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cpfl.com.br/mini-e-microgeracao) |
| Procuração | Procuração do Titular da UC (PF / PJ — Regras Cartilha GD CPFL) (`Cartilha GD CPFL · GED-15303`) | `sem_url_cadastrada` | [Abrir página/link](https://rge-rs.com.br/normas-tecnicas) |
| Termos & Vistoria | Declaração de Conformidade SCRPI / Zero Grid (GED-15303) e Termo Art. 73-A (`GED-15303 · Zero Grid / LPI / Art. 73-A`) | `bloqueio_cloudflare_captcha` (HTTP 403) | [Abrir página/link](https://www.cpfl.com.br/sites/cpfl/files/2025-01/Declara%C3%A7%C3%A3o%20de%20Conformidade%20-%20SCRPI_GED15303%20-%20ZeroGrid.docx) |

## Energisa AC — Energisa Acre — Distribuidora de Energia S.A. (antiga Eletroacre) (`AC`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-ac/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa AC) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa Borborema — Energisa Borborema — Distribuidora de Energia S.A. (Campina Grande/PB) (`PB`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-borborema/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa Borborema) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa Minas Rio — Energisa Minas Rio — Distribuidora de Energia S.A. (incl. Nova Friburgo) (`MG, RJ, SP`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-minas-rio/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa Minas Rio) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa MS — Energisa Mato Grosso do Sul — Distribuidora de Energia S.A. (`MS`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-ms/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa MS) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa MT — Energisa Mato Grosso — Distribuidora de Energia S.A. (`MT`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-mt/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa MT) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa PB — Energisa Paraíba — Distribuidora de Energia S.A. (`PB`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-pb/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa PB) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa RO — Energisa Rondônia — Distribuidora de Energia S.A. (antiga Ceron) (`RO`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-ro/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa RO) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa SE — Energisa Sergipe — Distribuidora de Energia S.A. (`SE`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-se/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa SE) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa Sul-Sudeste — Energisa Sul-Sudeste — Distribuidora de Energia S.A. (`SP, PR, MG`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-sul-sudeste/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa Sul-Sudeste) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Energisa TO — Energisa Tocantins — Distribuidora de Energia S.A. (`TO`)

- **Grupo:** Grupo Energisa · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/energisa-to/`
- **Página oficial / Portal:** https://www.energisa.com.br/normas-tecnicas
- **Canal técnico:** Portal Energisa GD / Normas Técnicas (energisa.com.br/normas-tecnicas)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar | Norma Oficial NDU-013 (v9.0) — Conexão de GD em Baixa Tensão (Energisa TO) (`NDU-013`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) |
| Padrão de Entrada | Norma Oficial NDU-001 — Fornecimento de Energia em Tensão Secundária (BT) (`NDU-001`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) |
| Formulários | Formulários de Orçamento de Conexão, Orçamento Estimado e SCEE (Portal Energisa) (`NDU-013 · Formulários GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/para-sua-casa/servicos/outros-servicos/geracao-distribuida) |
| Procuração | Requisitos de Procuração para Micro e Minigeração — Central de Ajuda Energisa (`Orientação Oficial Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/ajuda/pergunta/qual-a-documentacao-necessaria-para-solicita-uma-micro-e-minigeracao) |
| Termos & Vistoria | Termos de Cadastro/Descadastro de Beneficiária, Modalidade e Troca de Titularidade (`Termos GD Energisa`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.energisa.com.br/termos-para-formularios) |
| Norma MMGD | Norma Oficial NDU-015 — Conexão de GD em Média Tensão (`NDU-015 (Jul/2026)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) |

## Neoenergia Brasília — Neoenergia Distribuição Brasília (antiga CEB-D) (`DF`)

- **Grupo:** Grupo Neoenergia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/neoenergia-brasilia/`
- **Página oficial / Portal:** https://www.neoenergia.com/web/brasilia/sua-casa/normas-tecnicas
- **Canal técnico:** Portal GD Neoenergia (Neoenergia Brasília) · Central 0800 012 2200

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, CAD / Unifilar | Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Brasília) (`DIS-NOR-031`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) |
| Padrão de Entrada | Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT) (`DIS-NOR-030`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) |
| Memorial Descritivo | Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar (`DIS-NOR-031 · Projeto Modelo`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) |
| Formulários | Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio (`Cartilha MMGD Neoenergia`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) |
| Procuração | Requisitos de Procuração Pública ou Particular (Portal Neoenergia) (`Diretrizes Neoenergia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.neoenergia.com/geracao-distribuida) |
| Termos & Vistoria | Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo (`DIS-NOR-082`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) |
| Norma MMGD | Norma Oficial DIS-NOR-033 (Mai/2025) — Minigeração MT (Figuras 1–5) (`DIS-NOR-033 (Mai/2025)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/rn/dis-nor-033-1-pdf?download=true) |

## Neoenergia Celpe — Neoenergia Pernambuco (Celpe) (`PE`)

- **Grupo:** Grupo Neoenergia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/neoenergia-celpe/`
- **Página oficial / Portal:** https://www.neoenergia.com/web/pernambuco
- **Canal técnico:** Portal GD Neoenergia (Neoenergia Celpe) · Central 0800 012 2200

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, CAD / Unifilar | Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Celpe) (`DIS-NOR-031`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) |
| Padrão de Entrada | Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT) (`DIS-NOR-030`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) |
| Memorial Descritivo | Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar (`DIS-NOR-031 · Projeto Modelo`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) |
| Formulários | Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio (`Cartilha MMGD Neoenergia`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) |
| Procuração | Requisitos de Procuração Pública ou Particular (Portal Neoenergia) (`Diretrizes Neoenergia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.neoenergia.com/geracao-distribuida) |
| Termos & Vistoria | Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo (`DIS-NOR-082`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) |
| Norma MMGD | Norma Oficial DIS-NOR-033 (Mai/2025) — Minigeração MT (Figuras 1–5) (`DIS-NOR-033 (Mai/2025)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/rn/dis-nor-033-1-pdf?download=true) |

## Neoenergia Coelba — Neoenergia Coelba — Cia. de Eletricidade do Estado da Bahia (`BA`)

- **Grupo:** Grupo Neoenergia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/neoenergia-coelba/`
- **Página oficial / Portal:** https://www.neoenergia.com/web/bahia
- **Canal técnico:** Portal GD Neoenergia (Neoenergia Coelba) · Central 0800 012 2200

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, CAD / Unifilar | Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Coelba) (`DIS-NOR-031`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) |
| Padrão de Entrada | Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT) (`DIS-NOR-030`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) |
| Memorial Descritivo | Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar (`DIS-NOR-031 · Projeto Modelo`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) |
| Formulários | Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio (`Cartilha MMGD Neoenergia`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) |
| Procuração | Requisitos de Procuração Pública ou Particular (Portal Neoenergia) (`Diretrizes Neoenergia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.neoenergia.com/geracao-distribuida) |
| Termos & Vistoria | Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo (`DIS-NOR-082`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) |
| Norma MMGD | Norma Oficial DIS-NOR-033 (Mai/2025) — Minigeração MT (Figuras 1–5) (`DIS-NOR-033 (Mai/2025)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/rn/dis-nor-033-1-pdf?download=true) |

## Neoenergia Cosern — Neoenergia Cosern — Cia. Energética do Rio Grande do Norte (`RN`)

- **Grupo:** Grupo Neoenergia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/neoenergia-cosern/`
- **Página oficial / Portal:** https://www.neoenergia.com/web/rn
- **Canal técnico:** Portal GD Neoenergia (Neoenergia Cosern) · Central 0800 012 2200

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, CAD / Unifilar | Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Cosern) (`DIS-NOR-031`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) |
| Padrão de Entrada | Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT) (`DIS-NOR-030`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) |
| Memorial Descritivo | Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar (`DIS-NOR-031 · Projeto Modelo`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) |
| Formulários | Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio (`Cartilha MMGD Neoenergia`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) |
| Procuração | Requisitos de Procuração Pública ou Particular (Portal Neoenergia) (`Diretrizes Neoenergia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.neoenergia.com/geracao-distribuida) |
| Termos & Vistoria | Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo (`DIS-NOR-082`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) |
| Norma MMGD | Norma Oficial DIS-NOR-033 (Mai/2025) — Minigeração MT (Figuras 1–5) (`DIS-NOR-033 (Mai/2025)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/rn/dis-nor-033-1-pdf?download=true) |

## Neoenergia Elektro — Neoenergia Elektro — Elektro Redes S.A. (`SP, MS`)

- **Grupo:** Grupo Neoenergia · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/neoenergia-elektro/`
- **Página oficial / Portal:** https://www.neoenergia.com/web/sp/normas-tecnicas
- **Canal técnico:** Portal GD Neoenergia (Neoenergia Elektro) · Central 0800 012 2200

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, CAD / Unifilar | Norma Oficial DIS-NOR-031 (Mai/2025) — Conexão de Microgeradores BT (Neoenergia Elektro) (`DIS-NOR-031`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) |
| Padrão de Entrada | Norma Oficial DIS-NOR-030 (Rev. 07) — Fornecimento em Tensão Secundária (BT) (`DIS-NOR-030`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) |
| Memorial Descritivo | Projeto Modelo Oficial MMGD (.XLSM) — FSA + Memorial Descritivo + Unifilar (`DIS-NOR-031 · Projeto Modelo`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/projeto-mmgd-neoenergia-distribuicao-brasilia-xlsm?download=true) |
| Formulários | Cartilha Interativa Oficial MMGD — Fluxo de Formulários, Documentação e Rateio (`Cartilha MMGD Neoenergia`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/brasilia/cartilha_mmgd_interativa_bsb_a4-pdf) |
| Procuração | Requisitos de Procuração Pública ou Particular (Portal Neoenergia) (`Diretrizes Neoenergia`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.neoenergia.com/geracao-distribuida) |
| Termos & Vistoria | Norma Oficial DIS-NOR-082 (Rev. 00 Out/2026) — SCRPI e Inversão de Fluxo (`DIS-NOR-082`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) |
| Norma MMGD | Norma Oficial DIS-NOR-033 (Mai/2025) — Minigeração MT (Figuras 1–5) (`DIS-NOR-033 (Mai/2025)`) | `bloqueio_403_ou_waf` (HTTP 403) | [Abrir página/link](https://www.neoenergia.com/documents/d/rn/dis-nor-033-1-pdf?download=true) |

## Amazonas Energia — Amazonas Energia S.A. (Âmbar Energia AM) (`AM`)

- **Grupo:** Independentes Norte · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/amazonas-energia/`
- **Página oficial / Portal:** https://website.ambarenergia-am.com.br/informacoes/normas-tecnicas/
- **Canal técnico:** Portal Normas Âmbar Energia AM (website.ambarenergia-am.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Termos & Vistoria | Norma Oficial de Conexão de Microgeradores BT (Abr/2026) — Amazonas / Âmbar AM (`Norma Microgeradores AM`) | `link_quebrado_404` (HTTP 404) | [Abrir página/link](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/04/Norma-de-Conexao-Acessante-a-Rede-Distribuicao-Microgeradores.pdf) |
| Padrão de Entrada | Norma Oficial de Fornecimento BT — Edificações Individuais (Jul/2026) e Coletivas (`NDEE-03 · BT Individuais`) | `link_quebrado_404` (HTTP 404) | [Abrir página/link](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/07/Norma-de-Fornecimento-de-Energia-Eletrica-em-BT-Edificacoes-Individuais-03.pdf) |
| Memorial Descritivo, Formulários | Requisitos de Memorial Descritivo A4 — Norma Microgeradores & Fornecimento BT AM (`Norma BT / DCA.F.065`) | `link_quebrado_404` (HTTP 404) | [Abrir página/link](https://website.ambarenergia-am.com.br/wp-content/uploads/2026/05/DCA.F.065-Solicitacao-de-Orcamento-de-Conexao-de-Microgeracao-e-Minigeracao-Distribuida.pdf) |
| Procuração | Procuração do Titular da UC — Amazonas / Âmbar Energia AM (`DCA.F.065 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://website.ambarenergia-am.com.br/informacoes/normas-tecnicas/) |
| CAD / Unifilar | Anexo III Oficial — Padrões Orientativos de Diagramas Unifilares (Micro e Minigeração) (`Anexo III · Micro & Mini GD`) | `link_quebrado_404` (HTTP 404) | [Abrir página/link](https://website.ambarenergia-am.com.br/wp-content/uploads/2022/07/Anexo-III-Padr%C3%B5es-Orientativos-Diagramas-Unifilares-Microgera%C3%A7%C3%A3o.pdf) |
| CAD / Unifilar | Anexo III Oficial — Padrões Orientativos de Diagramas Unifilares (Minigeração) (`Anexo III · Minigeração 75–2.500 kW`) | `link_quebrado_404` (HTTP 404) | [Abrir página/link](https://website.ambarenergia-am.com.br/wp-content/uploads/2022/07/Anexo-III-Padr%C3%B5es-Orientativos-Diagramas-Unifilares-Minigera%C3%A7%C3%A3o.pdf) |

## Roraima Energia — Roraima Energia S.A. (Âmbar Energia RR) (`RR`)

- **Grupo:** Independentes Norte · **Status local:** PRIORIDADE ALTA (0 PDFs no disco)
- **Pasta para soltar os arquivos:** `storage/normas_brutas/roraima-energia/`
- **Página oficial / Portal:** https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/
- **Canal técnico:** Portal Normas Âmbar Energia RR (ambarenergia-rr.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar, Termos & Vistoria | Norma Oficial DT-DTE-01/NT-001 (Ago/2026) — Micro e Minigeração Roraima / Âmbar RR (`DT-DTE-01/NT-001`) | `pagina_html_nao_binario` (HTTP 200) | [Abrir página/link](https://www.ambarenergia-rr.com.br/uploads/2026/08/d84e0dc9-e268-466d-8102-e6d50ac21f85.pdf) |
| Padrão de Entrada | Normas de Padrão de Entrada BT/MT — Portal Normas Técnicas Âmbar RR (`Normas BT/MT Âmbar RR`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/) |
| Formulários | Anexos de Solicitação e Consulta de Acesso — DT-DTE-01/NT-001 (`DT-DTE-01/NT-001 · Anexos`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/) |
| Procuração | Procuração do Titular da UC — Roraima / Âmbar Energia RR (`Procuração GD RR`) | `sem_url_cadastrada` | [Abrir página/link](https://www.ambarenergia-rr.com.br/informacoes/normas-tecnicas/) |

## Cemig-D — Cemig Distribuição S.A. (`MG`)

- **Grupo:** Cemig · **Status local:** 5 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cemig-d/`
- **Página oficial / Portal:** https://www.cemig.com.br/normas-tecnicas/normas-tecnicas-de-conexao/
- **Canal técnico:** Portal PART/APR Web (partapr.cemig.com.br) · Tel: 116 (MG) / 0800 721 0116

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Memorial Descritivo | Modelos Oficiais de Memorial Descritivo (Micro GD e Mini GD) — Manual GD Cemig (`ND-5.30 · Manual GD Cemig`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cemig.com.br/geracao-distribuida/manual-de-geracao-distribuida/) |
| Procuração | Procuração Obrigatória para Micro e Mini GD (Comunicado PART/APR Cemig) (`Comunicado PART/APR Cemig`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://partapr.cemig.com.br/PARTAPR/) |

## DCELT (Içara/SC) — DCELT Energia — Distribuidora Catarinense de Energia Elétrica (SC) (`SC`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/dcelt/`
- **Página oficial / Portal:** https://www.dcelt.com.br/
- **Canal técnico:** Portal DCELT Energia — Içara/SC (dcelt.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Padrão de Entrada BT DCELT Energia (SC · 220/380V) (`Padrão BT DCELT`) | `sem_url_cadastrada` | [Abrir página/link](https://www.dcelt.com.br/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — DCELT (Içara/SC) (`Memorial DCELT (Içara/SC)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.dcelt.com.br/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — DCELT (Içara/SC) (`Formulário GD DCELT (Içara/SC)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.dcelt.com.br/) |
| Procuração | Procuração do Titular da UC — DCELT (Içara/SC) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.dcelt.com.br/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — DCELT (Içara/SC) (`ABNT NBR 16690 · DCELT (Içara/SC)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.dcelt.com.br/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — DCELT (Içara/SC) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.dcelt.com.br/) |

## EFLJC (João Cesa) — EFLJC — Empresa Força e Luz João Cesa Ltda. (SC) (`SC`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/efljc/`
- **Página oficial / Portal:** https://joaocesa.com.br/normas_tecnicas
- **Canal técnico:** Portal EFLJC (João Cesa) (FECOERUSC)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Procuração | Procuração do Titular / Associado (EFLJC (João Cesa)) (`FECO-G-03 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://joaocesa.com.br/normas_tecnicas) |

## Eletrocar (Carazinho) — Eletrocar — Centrais Elétricas de Carazinho S.A. (RS) (`RS`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/eletrocar/`
- **Página oficial / Portal:** https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida
- **Canal técnico:** Plataforma Digital de Projetos Eletrocar (eletrocar.com.br/projetos/ver/33/geracao-distribuida)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Procedimentos para Conexão de Micro e Minigeração — Eletrocar (Vigência Set/2025) (`Norma GD Eletrocar`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida) |
| Padrão de Entrada | Norma Técnica DEC-NT Nº 001 (Fev/2025 + Errata Abr/2025) — Padrão BT Eletrocar (`DEC-NT Nº 001`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.eletrocar.com.br/noticias/ver/100/comunicado-importante-norma-tecnica-dec-nt-n001) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Eletrocar (Carazinho) (`Memorial Eletrocar (Carazinho)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida) |
| Procuração | Procuração do Titular da UC — Eletrocar (Carazinho) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Eletrocar (Carazinho) (`ABNT NBR 16690 · Eletrocar (Carazinho)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Eletrocar (Carazinho) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.eletrocar.com.br/projetos/ver/33/geracao-distribuida) |

## ELFSM (Santa Maria) — Empresa Luz e Força Santa Maria S.A. (ES) (`ES`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/elfsm/`
- **Página oficial / Portal:** https://portal.elfsm.com.br/downloads/
- **Canal técnico:** Portal Downloads ELFSM Santa Maria (portal.elfsm.com.br/downloads/)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma de Fornecimento de Energia Elétrica — Central Downloads ELFSM (`Norma Fornecimento ELFSM`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://portal.elfsm.com.br/downloads/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — ELFSM (Santa Maria) (`Memorial ELFSM (Santa Maria)`) | `sem_url_cadastrada` | [Abrir página/link](https://portal.elfsm.com.br/downloads/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — ELFSM (Santa Maria) (`Formulário GD ELFSM (Santa Maria)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://portal.elfsm.com.br/downloads/) |
| Procuração | Procuração do Titular da UC — ELFSM (Santa Maria) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://portal.elfsm.com.br/downloads/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — ELFSM (Santa Maria) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://portal.elfsm.com.br/downloads/) |

## Hidropan (Panambi) — Hidropan — Hidroelétrica Panambi S.A. (RS) (`RS`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** 2 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/hidropan/`
- **Página oficial / Portal:** https://www.hidropan.com.br/resolucao-aneel-1000-2021/
- **Canal técnico:** Portal Hidropan Panambi/RS (hidropan.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Hidropan (Panambi) (`Memorial Hidropan (Panambi)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.hidropan.com.br/resolucao-aneel-1000-2021/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Hidropan (Panambi) (`Formulário GD Hidropan (Panambi)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.hidropan.com.br/resolucao-aneel-1000-2021/) |
| Procuração | Procuração do Titular da UC — Hidropan (Panambi) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.hidropan.com.br/resolucao-aneel-1000-2021/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Hidropan (Panambi) (`ABNT NBR 16690 · Hidropan (Panambi)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.hidropan.com.br/resolucao-aneel-1000-2021/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Hidropan (Panambi) (`REN 1.000 / 1.059 · Vistoria`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.hidropan.com.br/resolucao-aneel-1000-2021/) |

## Nova Palma (UHENPAL) — Nova Palma Energia — Usina Hidroelétrica Nova Palma Ltda. (RS) (`RS`)

- **Grupo:** Concessionárias Regionais ANEEL · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/nova-palma-uhenpal/`
- **Página oficial / Portal:** https://www.novapalmaenergia.com.br/
- **Canal técnico:** Portal Nova Palma Energia / UHENPAL (novapalmaenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | RIC-BT RS — Padrão de Entrada BT Nova Palma Energia (`RIC-BT RS`) | `sem_url_cadastrada` | [Abrir página/link](https://www.novapalmaenergia.com.br/) |
| Memorial Descritivo | Modelo de Memorial Descritivo Técnico — Nova Palma (UHENPAL) (`Memorial Nova Palma (UHENPAL)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.novapalmaenergia.com.br/) |
| Formulários | Formulário de Solicitação de Orçamento de Conexão — Nova Palma (UHENPAL) (`Formulário GD Nova Palma (UHENPAL)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.novapalmaenergia.com.br/) |
| Procuração | Procuração do Titular da UC — Nova Palma (UHENPAL) (`REN 1.000/2021 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.novapalmaenergia.com.br/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar / Multifilar ABNT — Nova Palma (UHENPAL) (`ABNT NBR 16690 · Nova Palma (UHENPAL)`) | `sem_url_cadastrada` | [Abrir página/link](https://www.novapalmaenergia.com.br/) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria — Nova Palma (UHENPAL) (`REN 1.000 / 1.059 · Vistoria`) | `sem_url_cadastrada` | [Abrir página/link](https://www.novapalmaenergia.com.br/) |

## CERBRANORTE (SC) — CERBRANORTE — Cooperativa de Eletrificação Braço do Norte (SC) (`SC`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cerbranorte/`
- **Página oficial / Portal:** https://www.cerbranorte.com.br/
- **Canal técnico:** Portal CERBRANORTE (SC) (FECOERUSC)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD, Memorial Descritivo, CAD / Unifilar, Termos & Vistoria | Norma Oficial FECOERUSC FECO-G-03 (V 01/2026) — Micro e Minigeração (CERBRANORTE (SC)) (`FECO-G-03`) | `erro_http` (HTTP 415) | [Abrir página/link](https://www.cooperalianca.com.br/downloads/515) |
| Padrão de Entrada | Norma FECO-D-04 — Fornecimento em Tensão Secundária BT (CERBRANORTE (SC)) (`FECO-D-04`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cerbranorte.com.br/) |
| Formulários | Formulários de Solicitação de Orçamento de Conexão (CERBRANORTE (SC)) (`FECO-G-03 · Formulários`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerbranorte.com.br/) |
| Procuração | Procuração do Titular / Associado (CERBRANORTE (SC)) (`FECO-G-03 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cerbranorte.com.br/) |

## CERFOX (RS) — CERFOX — Cooperativa de Distribuição de Energia Fontoura Xavier (RS) (`RS`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cerfox/`
- **Página oficial / Portal:** https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao
- **Canal técnico:** Portal CERFOX (RS) · FECOERGS (Sistema Useall P3)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | RIC-BT FECOERGS — Regulamento de Instalações Consumidoras BT (CERFOX (RS)) (`RIC-BT RS / FECOERGS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Formulários | Anexo I (XLS) — Dados para Geração Distribuída Fotovoltaica (Portal FECOERGS) (`FECOERGS · Anexo I`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Procuração | Procuração do Associado/Titular da UC (CERFOX (RS)) (`OTD 035.01.08 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria (CERFOX (RS)) (`OTD 035.01.08 · REN 1.000`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerfox.com.br/geracao-distribuida) |

## CERIM (SP) — CERIM — Cooperativa de Eletrificação e Desenvolvimento da Região de Itu-Mairinque (SP) (`SP`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** 2 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cerim/`
- **Página oficial / Portal:** https://www.cerim.com.br/inf_tecnicas
- **Canal técnico:** Sistema P3Tec (portal.cerim.com.br/p3tec) · Tel: 0800 770 6280

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Memorial Descritivo | Diretrizes de Memorial Técnico e Dicas Anti-Reprova — Portal GD CERIM (`NTC-D-09 · Portal GD`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerim.com.br/inf_tecnicas) |
| Formulários | Pacote Oficial de Formulários CERIM — Anexos E, F, G1, G2, REIDI e BESS/Bateria (`CERIM · Anexos E/F/G/BESS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerim.com.br/inf_tecnicas) |
| Procuração | Procuração do Titular da UC — Protocolo P3Tec CERIM (`NTC-D-09 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.cerim.com.br/inf_tecnicas) |
| CAD / Unifilar | Templates Oficiais de Diagrama Unifilar CERIM (.DWG e .PDF — Inversor e Microinversor) (`NTC-D-09 · Modelos .DWG/.PDF`) | `bloqueio_cloudflare_captcha` (HTTP 200) | [Abrir página/link](https://www.cerim.com.br/inf_tecnicas) |
| Termos & Vistoria | Declarações de Conformidade TRT 1 e 2 + Formulários BESS / Rateio SCEE (Anexo 10) (`CERIM · Declarações / BESS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cerim.com.br/inf_tecnicas) |

## CERMISSÕES (RS) — CERMISSÕES — Cooperativa de Distribuição de Energia das Missões (RS) (`RS`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/cermissoes/`
- **Página oficial / Portal:** https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao
- **Canal técnico:** Portal CERMISSÕES (RS) · FECOERGS

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | RIC-BT FECOERGS — Regulamento de Instalações Consumidoras BT (CERMISSÕES (RS)) (`RIC-BT RS / FECOERGS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Formulários | Anexo I (XLS) — Dados para Geração Distribuída Fotovoltaica (Portal FECOERGS) (`FECOERGS · Anexo I`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Procuração | Procuração do Associado/Titular da UC (CERMISSÕES (RS)) (`OTD 035.01.08 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria (CERMISSÕES (RS)) (`OTD 035.01.08 · REN 1.000`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.cermissoes.com.br/categoria-documentos/normas-tecnicas/) |

## CERTEL (RS) — CERTEL Energia — Cooperativa Regional de Desenvolvimento Teutônia (RS) (`RS`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** 2 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/certel/`
- **Página oficial / Portal:** https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao
- **Canal técnico:** Portal CERTEL (RS) · FECOERGS

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | RIC-BT FECOERGS — Regulamento de Instalações Consumidoras BT (CERTEL (RS)) (`RIC-BT RS / FECOERGS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Formulários | Anexo I (XLS) — Dados para Geração Distribuída Fotovoltaica (Portal FECOERGS) (`FECOERGS · Anexo I`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Procuração | Procuração do Associado/Titular da UC (CERTEL (RS)) (`OTD 035.01.08 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria (CERTEL (RS)) (`OTD 035.01.08 · REN 1.000`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.certel.com.br/) |

## COPREL (RS) — COPREL Cooperativa de Energia (Ibirubá/RS) (`RS`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** 2 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/coprel/`
- **Página oficial / Portal:** https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao
- **Canal técnico:** Portal COPREL (RS) · FECOERGS

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | RIC-BT FECOERGS — Regulamento de Instalações Consumidoras BT (COPREL (RS)) (`RIC-BT RS / FECOERGS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Formulários | Anexo I (XLS) — Dados para Geração Distribuída Fotovoltaica (Portal FECOERGS) (`FECOERGS · Anexo I`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Procuração | Procuração do Associado/Titular da UC (COPREL (RS)) (`OTD 035.01.08 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria (COPREL (RS)) (`OTD 035.01.08 · REN 1.000`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.coprel.com.br/) |

## CRERAL (RS) — CRERAL — Cooperativa Regional de Eletrificação Rural do Alto Uruguai (RS) (`RS`)

- **Grupo:** Cooperativas Permissionárias · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/creral/`
- **Página oficial / Portal:** https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao
- **Canal técnico:** Portal CRERAL (RS) · FECOERGS

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | RIC-BT FECOERGS — Regulamento de Instalações Consumidoras BT (CRERAL (RS)) (`RIC-BT RS / FECOERGS`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Formulários | Anexo I (XLS) — Dados para Geração Distribuída Fotovoltaica (Portal FECOERGS) (`FECOERGS · Anexo I`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Procuração | Procuração do Associado/Titular da UC (CRERAL (RS)) (`OTD 035.01.08 · Procuração`) | `sem_url_cadastrada` | [Abrir página/link](https://www.fecoergs.com.br/pagina.php?cont=padroesMicroGeracao) |
| Termos & Vistoria | Termos de Rateio SCEE, Inversão de Fluxo e Vistoria (CRERAL (RS)) (`OTD 035.01.08 · REN 1.000`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.creral.com.br/Documentos?pagina=7) |

## Copel-DIS — Copel Distribuição S.A. (`PR`)

- **Grupo:** Copel · **Status local:** 1 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/copel-dis/`
- **Página oficial / Portal:** https://www.copel.com/site/copel-distribuicao/geracao-distribuida/conexao/
- **Canal técnico:** Copel Portal GD / Sistema SOL (copel.com/site/copel-distribuicao/geracao-distribuida)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Norma MMGD | Norma Técnica Copel NTC 905200 — Acesso de Micro e Minigeração Distribuída (`NTC 905200`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) |
| Padrão de Entrada | Norma Técnica Copel NTC 901100 — Fornecimento em Tensão Secundária (BT) (`NTC 901100`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/conexao/) |
| Memorial Descritivo | Memorial Descritivo Modelo UFV (.DOCX) — Central 'Monte o Projeto' Copel (`NTC 905200 · Modelo UFV Word`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) |
| Formulários | Formulário de Adesão ao SCEE & Modelos por Modalidade (BT / PT ≤ 300 kVA / Cabine) (`NTC 905200 · Central de Modelos`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) |
| CAD / Unifilar | Padrão de Diagrama Unifilar Copel (NTC 905200 / NTC 901100) (`NTC 905200 · NTC 901100`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.copel.com/site/copel-distribuicao/geracao-distribuida/monte-o-projeto/) |

## EDP ES — EDP Espírito Santo Distribuição de Energia S.A. (`ES`)

- **Grupo:** Grupo EDP Brasil · **Status local:** 4 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/edp-es/`
- **Página oficial / Portal:** https://www.edp.com.br/normas-e-padroes-tecnicos/
- **Canal técnico:** EDP Online / Portal GINP (EDP ES)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Formulários | Formulários de Solicitação de Acesso & Anexos — Portal EDP Online (`PT.DT.PDN.00059 v8 · EDP Online`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.edp.com.br/normas-e-padroes-tecnicos/) |
| Procuração | Procuração do Titular (Item 6 — Checklist Cartilha MMGD EDP) (`Cartilha MMGD EDP`) | `sem_url_cadastrada` | [Abrir página/link](https://www.edp.com.br/normas-e-padroes-tecnicos/) |

## EDP SP — EDP São Paulo Distribuição de Energia S.A. (`SP`)

- **Grupo:** Grupo EDP Brasil · **Status local:** 4 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/edp-sp/`
- **Página oficial / Portal:** https://www.edp.com.br/normas-e-padroes-tecnicos/
- **Canal técnico:** EDP Online / Portal GINP (EDP SP)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Formulários | Formulários de Solicitação de Acesso & Anexos — Portal EDP Online (`PT.DT.PDN.00059 v8 · EDP Online`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.edp.com.br/normas-e-padroes-tecnicos/) |
| Procuração | Procuração do Titular (Item 6 — Checklist Cartilha MMGD EDP) (`Cartilha MMGD EDP`) | `sem_url_cadastrada` | [Abrir página/link](https://www.edp.com.br/normas-e-padroes-tecnicos/) |

## Enel CE — Enel Distribuição Ceará (antiga Coelce) (`CE`)

- **Grupo:** Grupo Enel Brasil · **Status local:** 4 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/enel-ce/`
- **Página oficial / Portal:** https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html
- **Canal técnico:** Portal GD Enel CE (enel.com.br / PortalGD)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Normas de Padrão de Entrada BT/MT — Portal Normas Técnicas (Enel CE) (`Padrão BT Enel (LIG-BT / NT)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html) |
| Memorial Descritivo | Lista Oficial de Documentação & Requisitos de Memorial Descritivo (Enel) (`Documentação GD Enel`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/Corporativo_e_Governo/geracao-distribuida/canais-de-atendimento/documentacao-necessaria.html) |
| Procuração | Procuração Oficial para Representante Legal / Integrador (Regras Enel) (`Regras de Atendimento Enel`) | `sem_url_cadastrada` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html) |

## Enel RJ — Enel Distribuição Rio (antiga Ampla) (`RJ`)

- **Grupo:** Grupo Enel Brasil · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/enel-rj/`
- **Página oficial / Portal:** https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html
- **Canal técnico:** Portal GD Enel RJ (enel.com.br / PortalGD)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Normas de Padrão de Entrada BT/MT — Portal Normas Técnicas (Enel RJ) (`Padrão BT Enel (LIG-BT / NT)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html) |
| Memorial Descritivo | Lista Oficial de Documentação & Requisitos de Memorial Descritivo (Enel) (`Documentação GD Enel`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/Corporativo_e_Governo/geracao-distribuida/canais-de-atendimento/documentacao-necessaria.html) |
| Procuração | Procuração Oficial para Representante Legal / Integrador (Regras Enel) (`Regras de Atendimento Enel`) | `sem_url_cadastrada` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html) |

## Enel SP — Enel Distribuição São Paulo (antiga Eletropaulo) (`SP`)

- **Grupo:** Grupo Enel Brasil · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/enel-sp/`
- **Página oficial / Portal:** https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html
- **Canal técnico:** Portal GD Enel SP (enel.com.br / PortalGD)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Normas de Padrão de Entrada BT/MT — Portal Normas Técnicas (Enel SP) (`Padrão BT Enel (LIG-BT / NT)`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html) |
| Memorial Descritivo | Lista Oficial de Documentação & Requisitos de Memorial Descritivo (Enel) (`Documentação GD Enel`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/Corporativo_e_Governo/geracao-distribuida/canais-de-atendimento/documentacao-necessaria.html) |
| Procuração | Procuração Oficial para Representante Legal / Integrador (Regras Enel) (`Regras de Atendimento Enel`) | `sem_url_cadastrada` | [Abrir página/link](https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html) |

## CEEE Equatorial — CEEE Equatorial — Cia. Estadual de Distribuição de Energia Elétrica (RS) (`RS`)

- **Grupo:** Grupo Equatorial Energia · **Status local:** 4 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/ceee-equatorial/`
- **Página oficial / Portal:** https://ceee.equatorialenergia.com.br/
- **Canal técnico:** Portal GD CEEE Equatorial (ceee.equatorialenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão (`NT.00001.EQTL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |
| Procuração | Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL) (`NT.00020.EQTL · Anexo I`) | `sem_url_cadastrada` | [Abrir página/link](https://ceee.equatorialenergia.com.br/) |

## Equatorial AL — Equatorial Alagoas Distribuidora de Energia S.A. (antiga Ceal) (`AL`)

- **Grupo:** Grupo Equatorial Energia · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/equatorial-al/`
- **Página oficial / Portal:** https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/
- **Canal técnico:** Portal GD Equatorial AL (al.equatorialenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão (`NT.00001.EQTL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |
| Procuração | Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL) (`NT.00020.EQTL · Anexo I`) | `sem_url_cadastrada` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |

## Equatorial AP (CEA) — CEA Equatorial — Cia. de Eletricidade do Amapá (`AP`)

- **Grupo:** Grupo Equatorial Energia · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/equatorial-ap/`
- **Página oficial / Portal:** https://ap.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/
- **Canal técnico:** Portal GD Equatorial AP (CEA) (ap.equatorialenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão (`NT.00001.EQTL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |
| Procuração | Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL) (`NT.00020.EQTL · Anexo I`) | `sem_url_cadastrada` | [Abrir página/link](https://ap.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |

## Equatorial GO — Equatorial Goiás Distribuidora de Energia S.A. (antiga Enel GO / Celg) (`GO`)

- **Grupo:** Grupo Equatorial Energia · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/equatorial-go/`
- **Página oficial / Portal:** https://go.equatorialenergia.com.br/institucional/normas-tecnicas/
- **Canal técnico:** Portal GD Equatorial GO (go.equatorialenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão (`NT.00001.EQTL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |
| Procuração | Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL) (`NT.00020.EQTL · Anexo I`) | `sem_url_cadastrada` | [Abrir página/link](https://go.equatorialenergia.com.br/institucional/normas-tecnicas/) |

## Equatorial MA — Equatorial Maranhão Distribuidora de Energia S.A. (antiga Cemar) (`MA`)

- **Grupo:** Grupo Equatorial Energia · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/equatorial-ma/`
- **Página oficial / Portal:** https://ma.equatorialenergia.com.br/
- **Canal técnico:** Portal GD Equatorial MA (ma.equatorialenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão (`NT.00001.EQTL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |
| Procuração | Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL) (`NT.00020.EQTL · Anexo I`) | `sem_url_cadastrada` | [Abrir página/link](https://ma.equatorialenergia.com.br/) |

## Equatorial PA — Equatorial Pará Distribuidora de Energia S.A. (antiga Celpa) (`PA`)

- **Grupo:** Grupo Equatorial Energia · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/equatorial-pa/`
- **Página oficial / Portal:** https://pa.equatorialenergia.com.br/
- **Canal técnico:** Portal GD Equatorial PA (pa.equatorialenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão (`NT.00001.EQTL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |
| Procuração | Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL) (`NT.00020.EQTL · Anexo I`) | `sem_url_cadastrada` | [Abrir página/link](https://pa.equatorialenergia.com.br/) |

## Equatorial PI — Equatorial Piauí Distribuidora de Energia S.A. (antiga Cepisa) (`PI`)

- **Grupo:** Grupo Equatorial Energia · **Status local:** 3 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/equatorial-pi/`
- **Página oficial / Portal:** https://pi.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/
- **Canal técnico:** Portal GD Equatorial PI (pi.equatorialenergia.com.br)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Padrão de Entrada | Norma NT.00001.EQTL (Rev. 09) — Fornecimento de Energia Elétrica em Baixa Tensão (`NT.00001.EQTL`) | `apenas_link_portal_sem_pdf` | [Abrir página/link](https://al.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |
| Procuração | Procuração Autenticada / Digital do Titular (Critério Anexo I NT.00020.EQTL) (`NT.00020.EQTL · Anexo I`) | `sem_url_cadastrada` | [Abrir página/link](https://pi.equatorialenergia.com.br/institucional/leis-e-normas-tecnicas/normas-tecnicas/instalacao-de-padrao/) |

## Light — Light Serviços de Eletricidade S.A. (RJ) (`RJ`)

- **Grupo:** Light · **Status local:** 5 PDF(s) válido(s) já no disco
- **Pasta para soltar os arquivos:** `storage/normas_brutas/light/`
- **Página oficial / Portal:** https://www.light.com.br/SitePages/page-downloads.aspx
- **Canal técnico:** Light Virtual / Central de Downloads (light.com.br/SitePages/page-downloads.aspx)

| Categoria(s) | Documento / Código | Motivo | Link Oficial / URL Testada |
| --- | --- | --- | --- |
| Procuração | Procuração do Titular / Eleição de Representante (Subestação Compartilhada Light) (`Formulário Orçamento Light`) | `sem_url_cadastrada` | [Abrir página/link](https://www.light.com.br/SitePages/page-downloads.aspx) |


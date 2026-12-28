# Neoenergia no AutoSolar IA

**PR #54 em draft para revisão do Lucas.** A Energisa entrou na main pelo PR #53. Antes de integrar o #54, conferir a atualização da branch, os conflitos, as regressões combinadas, o CI e o preview logado Elektro em sucesso e erro. Sem deploy ou acesso à produção.

## Etapa 0 • diagnóstico da main 1f5c30a

Na etapa inicial as skills especializadas estavam indisponíveis. A revisão posterior usou as cinco skills listadas no fim do documento. A equipe pode reproduzir a análise diretamente no código e nas fontes abaixo. Leitura estática dos nove anexos, sem executar macros, controles ou fórmulas. O relatório disponível era o PDF de 25/12/2026. Os relatos de Colmeia, Lopes, MCW (partes 1 e 2), Homolog Solar e IF Brasília foram confrontados pelo resumo desse relatório, sem validação independente dos vídeos.

Uma implementação comum reduz divergências de cálculo e simplifica regressões, mas pode transferir exigências indevidas entre portais. Cinco implementações autônomas permitem calendários locais e criam cinco caminhos para validar documentos e segurança. Recomendo uma base versionada com perfis por sigla, regras específicas isoladas e decisão de prontidão por projeto. Somente Elektro pode concluir a revisão neste recorte. A troca de empresa deve invalidar a conferência e os modelos anteriores.

| Pendência | Estado encontrado e evidência | Aderência | Ação |
|---|---|---|---|
| Cinco empresas | utility_modules/neoenergia.py registra cinco siglas com um portal genérico e status compartilhado | Parcial | Perfis, fontes, roteamento e travas locais |
| UC, contatos, classe, subgrupo, endereço e GMS | canonical_source.py, location.py e test_golden_elektro.py | Já se enquadra | Ler as mesmas fontes e testar |
| Fases, strings, potência, área e proteção | engineering_engine.py e bt_entry.py calculam entrada e circuitos. Falta classificação do portal | Parcial | Derivar faixa, comparar carga e categoria |
| Escopo e desequilíbrio | scope_errors já trata mono em tri, 63 A, BESS e 75 kW | Parcial | Preservar e ampliar paradas. Qualificar exceção de tensão |
| Ordem dos equipamentos | engine/unifilar/overrides/neoenergia.py desenha DJ antes do medidor | Não se enquadra | Medidor antes do DJ e decisão escrita |
| Fatura, campo e documentos | guided_flow_service.py conserva campos extras. Identificação e ART já têm upload. Falta conferência do modelo baixado | Parcial | Reusar armazenamento privado e separar etapas |
| Prontidão | protocol.py exige revisão estática, todos os entregáveis oficiais e ausência de instruções de assinatura. evaluate_findings gera duas pendências permanentes | Não se enquadra | Exigir conferência verificável do projeto e respeitar os bloqueios técnicos |
| ART/TRT e PDF emitido | art_evidence.py compara hash, titular e projeto | Já se enquadra | Preservar e acrescentar conferência de atividade e dos requisitos aplicáveis de quitação |
| Pacote | homologation_service.py exporta DXF, PDF, memorial, placa e ART. dossier_manifest.py e dossier_crosscheck.py indexam e comparam saídas | Parcial | Incluir compensação, blocos, modelos separados, fontes e hashes, proteger PDF e ZIP |
| Acompanhamento | Manifesto sem histórico específico de retorno | Não se enquadra | Registrar etapas e texto efetivo de devolutiva |

## Matriz normativa

| Regra | Fonte | Confiança | Empresa | Comportamento |
|---|---|---|---|---|
| Rede e categoria | [030 rev.07](https://www.neoenergia.com/documents/d/bahia/dis-nor-030-rev07), tabela 3 e nota 18 | Oficial | Elektro | Conferir kW mono/bi e demanda kVA tri. Rede 380/220 somente na parte atendida de São João da Boa Vista com evidência. Lacunas e rural ficam em estudo |
| DJ após medição | 030 §6.12.1.1 × [031 rev.02](https://www.neoenergia.com/documents/d/rn/dis-nor-031?download=true) §7.8.3 | Conflito oficial | Elektro | Desenhar pela 030 e exigir confirmação escrita |
| Fases, 63 A, proteção e placa | 031 §§7.6–7.8, 7.11 | Oficial | Grupo | Bloquear mono em tri, excesso e proteção incompatível. Confirmar aplicação do limite |
| Inversor | 031 §7.7.1, [cartilha](https://www.neoenergia.com/documents/d/sp/cartilha_mmgd_interativa_elektro_a4-pdf) pp. 8–10 | Oficial, sem dispensa geral acima de 10 kW | Elektro | Exigir modelo e tensão, certificado ou evidência de homologação. Registrar critério acima de 10 |
| Fatura, potência, UC, acesso e padrão | [Motivos de reprovação](https://www.neoenergia.com/documents/d/sp/neoenergia_mmgd_02_reprovacao-projeto-nekt-pdf) e cartilha | Oficial | Elektro | Tratar inconsistências antes do protocolo. Conferir cadastro e assinaturas |
| Cadastro do projetista e documentos gerados | [Página GD](https://www.neoenergia.com/web/sp/seu-negocio/geracao-distribuida) e [Portal](https://gdneoenergiaelektro.neoenergia.com/) | Público, interior autenticado pendente | Elektro | Baixar, conferir e reanexar no portal. Preservar nome. O unifilar completo é separado |
| E-mail, carga cadastrada, tela e nomenclatura | Relatos no relatório | Prática | Local | Alertar e exigir tratamento registrado da divergência por decisão de produto. Sem inventar texto de reprovação |
| CNAE, tecnologia, kA no formulário e datum explícito | Sem confirmação no formulário público | Incerta | Elektro | Campos opcionais. Confirmar exigências no portal real. Justificar DPS, gPV e aterramento tecnicamente |
| Planilha MMGD | XLSM Brasília, FSA Micro <=10, FSA Micro >10, FSA Mini, MD, DU, Dados, Modelos, config | Mapa histórico | Brasília | Mapear faixas, sem importar inversores ou ativar protocolo |
| FRP, ND.64-F-001/002/005, ND.65 v2020, F-PDS 1/2 | Percentuais, apresentação, consulta e solicitação, checklist e formulários de acesso | Histórica | Sem extensão de vigência | Referência de campos e casos especiais. Não habilitar minigeração |
| Vistoria e orçamento | Cartilha pp. 7 e 11 | Oficial | Elektro | 15/30 dias sem/com obras, 5 úteis BT como expectativas. Não prometer datas |
| Outras regras locais | Portais próprios, sem conjunto de modelos autenticados conferido | Incompleta | Coelba, Pernambuco, Cosern e Brasília | Estudo por distribuidora até evidência local |

## Plano de execução

1. Versionar fontes, separar as cinco empresas e delimitar escopo.
2. Reutilizar dados canônicos e EngineeringResult. Acrescentar dados de campo e anexos privados.
3. Comparar potência, ligação, fatura, proteção, cadastro, ART, rateio e conflitos.
4. Corrigir a ordem elétrica e produzir saídas de suporte distintas das oficiais. Verificar hashes, divergências e prontidão.
5. Registrar acompanhamento. Rodar casos dourados, regressões e CI antes da revisão.

## Execução por etapa

1. Perfis versionados em `neo_gd/profiles.py`, URLs públicas, hashes SHA-256 e limites da tabela 3. O código de Pernambuco mantém a chave legada Celpe. Brasília tem o mapa histórico da planilha. As quatro empresas fora da Elektro ficam em estudo.
2. `guided_flow_service.py` e o formulário de documentos reutilizam os dados canônicos, a localização, o EngineeringResult, a ART e as fotos existentes. Campos de vistoria, justificativas e comparação com a fatura são decisões humanas. Novos PDFs no armazenamento privado do projeto, sem migração.
3. `neo_gd/validation.py` delimita o escopo e verifica categorias, potência, fases, cadastro, proteções e rateio. A revisão é vinculada à versão salva, ator, data e hashes. O documento do conselho mantém sua conferência independente. O fluxo conserva as travas de engenharia e conferência cruzada.
4. Prancha Elektro com medidor antes do disjuntor, DXF editável, lista local, complemento do memorial com blocos e manifesto. O ZIP preserva os originais e nomes por campo. O PDF consolidado indexa os anexos por SHA-256. Só o ZIP contém os originais do portal. Os modelos gerados internamente são apoio.
5. Histórico de protocolo e devolutiva informado pelo integrador. A página de GD Elektro indica conferência em cinco dias úteis e até 120 dias após o recebimento do relatório para solicitar nova vistoria. O prazo de três dias úteis do relatório continua a confirmar.

## Limites e revisão

- Confirmar no Portal GD autenticado as versões, campos e assinaturas, a exigência de certificado acima de 10 kW e o tratamento de casos locais. A conferência é humana e não autentica assinatura digital, quitação ou situação no INMETRO. Não houve envio à distribuidora.
- Sem texto real de devolutiva, não foi criada regra de reprovação baseada em relato. A extensão das outras quatro distribuidoras depende de documentos locais próprios.
- Solicitar à Elektro confirmação escrita da ordem de entrada. Revalidar em campo tensão, padrão, topologia e prancha antes de uso. As restrições existentes do gerador de pranchas se aplicam.

## Roteiro para a revisão

- A cartilha, pp. 19–21, conta a geradora na quantidade de UCs. A lista exibe o total e recebe somente as demais linhas. A implementação automática é conservadora e exige 100% nas beneficiárias, com documento idêntico ao titular. Casos de matriz e filial, documentação distinta ou resíduo exigem análise manual. Essa limitação do produto não é regra universal da distribuidora.
- A tabela 1 da DIS-NOR-030 inclui as duas redes da Coelba. A tabela 2 atende Pernambuco, Cosern e Brasília. A tabela 3 da Elektro tem faixas próprias. Não preencher lacunas de M0 ou M2 com a tabela de outra empresa. T5 e ramal de 95 mm² exigem análise de medição indireta.
- Para reproduzir o caminho positivo, executar `test_versao_conferida_com_anexos_reais` em `backend/tests/test_neoenergia_grupo.py`. O cenário usa dados sintéticos em SQLite. Compare a ordem e a referência da revisão no DXF, os originais por campo no ZIP e os hashes no manifesto. Trocar a lista invalida a conferência. A prévia avulsa permanece estudo.
- A ART e as consultas externas são conferidas pelo responsável. A plataforma verifica o conteúdo legível da ART, o vínculo, a integridade dos anexos e as declarações salvas. O conteúdo dos modelos do portal e dos comprovantes de equipamento não é validado automaticamente. As versões anteriores ficam no cofre do projeto e participam da limpeza por exclusão ou anonimização.

## Revisão do PR 54 após a integração da Energisa

A revisão usou brainstorming, writing-plans, planning-and-task-breakdown, code-simplification e code-review-and-quality. O diagnóstico inicial acima é histórico. A revisão da exportação identificou eventos no manifesto, textos livres no complemento, leituras repetidas e substituições sem limite. O rebase sobre `e60eddc` preservou as permissões, a revisão e a fila de limpeza da ESS.

O manifesto pronto Elektro inclui digest, data, identificador do usuário, versão das regras, hashes das fontes e dos documentos. A identidade do titular e os dados técnicos necessários continuam nos documentos próprios. Notas, protocolo e devolutivas ficam no projeto. A conferência é interna e não verifica habilitação do usuário como RT.

### Retenção de arquivos privados

- Por campo de anexo Elektro, manter o atual e até cinco anteriores. A política é por quantidade, sem prazo de expiração por idade. Versões anteriores contam nas cotas físicas de arquivos e bytes. A cota precisa comportar o novo envio antes da substituição.
- Na substituição ou no arquivamento de modelos por troca de distribuidora, expurgar o mais antigo que exceder o teto. Conferir tenant, projeto, tipo e referências em uso. Registrar `NEO_HISTORY_PURGED` com ator, projeto, tipo e hash. A falha de remoção bloqueia a operação. Exclusão e anonimização removem atuais e anteriores.
- Gravar sem manter a linha do projeto bloqueada, reler a versão sob bloqueio e descartar o novo objeto em conflito. A avaliação usa metadados. Arquivos legados sem integridade verificável exigem reanexo. Na montagem de ZIP ou PDF, comparar tamanho e SHA-256 com o conteúdo real antes de entregar o pacote. Nomes originais de PDF limitados a 180 bytes UTF-8 e a um segmento seguro, sem renomear.

### Preview autenticado da Elektro

Validação em Chromium com o build local do AutoSolar, banco SQLite isolado e conta de teste. As capturas mostram somente a área da conferência e o aviso de conflito. A conferência é uma ação interna da conta autenticada. O exemplo permanece em estudo, com outras pendências e exportação pronta bloqueada.

1. Em um projeto de teste Elektro com a etapa 4 disponível, abrir a subetapa 4.6 em duas abas.
2. Na primeira aba, habilitar beneficiárias e informar um CPF inválido. Verificar a indicação ao lado do campo e o bloqueio da conferência. Corrigir o CPF e verificar a máscara e o aviso de alterações por salvar. Voltar ao estado original.
3. Na segunda aba, mudar e salvar a versão dos modelos. Tentar conferir na primeira aba ainda desatualizada. O servidor deve rejeitar a versão antiga com HTTP 409 e a tela deve explicar como prosseguir.

![Aviso de versão alterada no AutoSolar](elektro-conflito.png)

4. Recarregar a primeira aba, conferir os dados atuais e registrar a conferência. Verificar o retorno HTTP 200, recarregar e conferir autor, data e código. O botão deve explicar que a versão já foi conferida. Abrir os detalhes avançados para consultar os hashes.

![Registro interno da versão salva por conta sintética](elektro-conferencia.png)

A consulta do Portal GD autenticado e a conferência de documentos e assinaturas reais continuam pendentes de Lucas, RT e integrador.

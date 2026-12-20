# Energisa B · conferência de 18/12/2026

A consulta às visões de auditoria e ao Storage privado conferiu as contagens do Passo 0. Foram selecionados 16 vínculos de normas e desenhos entre os 44 registros das quatro distribuidoras. Os PDFs da NDU-013 aparecem em duas categorias por ID. A igualdade dos objetos e tamanhos com o lote A permitiu conferir os três hashes em cache e reaproveitar a triagem das 424 páginas. Foram reconferidas em imagem as tabelas de tensão, entrada e conexão e a figura de referência. Os anexos de equipamentos e formulários administrativos ficaram fora do recorte.

## Fontes e vigência

| Fonte no Supabase | Capa | Histórico | Conteúdo consultado |
|---|---|---|---|
| [NDU-013](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-12/NDU%20013%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20Baixa%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o.pdf) | 9.0 · abr/2026 | 26/10/2026, p. 69 | 113 páginas. Figuras 013.01, 09, 11, 12 e 13 nas pp. 72–73 e 80–83. Memorial na p. 98. |
| [NDU-001](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20001%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria%20a%20Edifica%C3%A7%C3%B5es%20Individuais_0.pdf) | 7.0 · nov/2024 | 01/07/2024, p. 161 | 162 páginas. Redes na p. 21, proteção nas pp. 50–52, tabelas 16 e 18 nas pp. 73 e 78. |
| [NDU-015](https://www.energisa.com.br/sites/energisa/files/media/documents/2026-07/NDU%20015%20-%20Crit%C3%A9rios%20para%20a%20Conex%C3%A3o%20em%20M%C3%A9dia%20Tens%C3%A3o%20de%20Acessantes%20de%20Gera%C3%A7%C3%A3o%20Distribu%C3%ADda%20ao%20Sistema%20de%20Distribui%C3%A7%C3%A3o_0.pdf) | 8.0 · abr/2026 | 26/10/2026, p. 104 | 149 páginas. Recortes em MT para consulta, sem habilitação de CAD em MT. |

As páginas 2 das NDU-013 e 015 informam início em 01/04 e 25/04/2026. Os históricos têm datas posteriores. Preservar essa distinção até a conferência no portal. A consulta pública retornou ProxyError 403 no CONNECT, inclusive na segunda tentativa. A URL da 015 vem do catálogo CAD. Os hashes comprovam os arquivos consultados no acervo privado. Nenhuma edição foi declarada vigente apenas pela data da URL.

A NDU-001 aparece no cadastro com referência a julho de 2026, mas o PDF é a v7.0 de novembro de 2024. A p. 90 do próprio arquivo, logo depois da Tabela 23, traz rodapé NDU-003 v8.0. O caderno preserva essa ressalva. As provas usam a Tabela 16 e as notas das pp. 74–75.

## Aplicabilidade

- **Sergipe** consta na linha de 220 V da Tabela 5 da NDU-013, p. 45, com padrão bi ou trifásico até 17,7 kW. Em 380/220 V no interior, verificar aprovação prévia conforme a nota da p. 21. O ensaio cobre apenas 220/127 V.
- **Rondônia e Acre** aparecem em 220/127 V na Tabela 3 da p. 44 e na Tabela 16 da NDU-001 com a nota I da p. 74. A Tabela 5 da p. 45 da NDU-013 só informa limites de geração a 120 e 240 V para ERO e EAC. O ensaio de 220 V demonstra o desenho e o dimensionamento, com enquadramento de GD pendente. Não aplicar os limites de outras distribuidoras nem substituir inversores de 240 V por equipamentos de 220 V.
- **[Borborema](lotes/energisa-borborema_audit.md)** permanece em `pendente_documento`. A vinculação aos três PDFs do grupo não comprova atendimento pela EPB. Mantido o Universal, sem atribuição de caderno ou prova individual.

## Provas e documentos

A coluna de rede usa a ordem fase-fase / fase-neutro. As pranchas usam a ordem inversa, indicada no ensaio. Os dois cenários representam 4,44 e 11,70 kWp CC e inversores de 4 e 10 kW CA. As cargas, o endereço, o RT e os dados cadastrais reais não foram fornecidos. Os dois projetos são simulações com medição direta, sem transformador de acoplamento e sem armazenamento. A referência urbana sem proteção externa contra descargas atmosféricas usa o DPS de entrada classe II. O levantamento local deve substituir essas hipóteses.

| Distribuidora | Rede FF/FN | 4,44 kWp | 11,70 kWp | Modelo Norma | Erros / reparos |
|---|---|---|---|---|---|
| [Energisa SE](lotes/energisa-se_audit.md) | 220/127 V | [DXF](previews/energisa-se/individual-bi.dxf) · [PDF](previews/energisa-se/individual-bi.pdf) · [PNG](previews/energisa-se/individual-bi.png) | [DXF](previews/energisa-se/individual-tri.dxf) · [PDF](previews/energisa-se/individual-tri.pdf) · [PNG](previews/energisa-se/individual-tri.png) | [PDF](../../backend/assets/modelos_norma/modelo_diagrama_norma_energisa_se.pdf) | [0 / 0](previews/energisa-se/audit.json) |
| [Energisa RO](lotes/energisa-ro_audit.md) | 220/127 V | [DXF](previews/energisa-ro/individual-bi.dxf) · [PDF](previews/energisa-ro/individual-bi.pdf) · [PNG](previews/energisa-ro/individual-bi.png) | [DXF](previews/energisa-ro/individual-tri.dxf) · [PDF](previews/energisa-ro/individual-tri.pdf) · [PNG](previews/energisa-ro/individual-tri.png) | [PDF](../../backend/assets/modelos_norma/modelo_diagrama_norma_energisa_ro.pdf) | [0 / 0](previews/energisa-ro/audit.json) |
| [Energisa AC](lotes/energisa-ac_audit.md) | 220/127 V | [DXF](previews/energisa-ac/individual-bi.dxf) · [PDF](previews/energisa-ac/individual-bi.pdf) · [PNG](previews/energisa-ac/individual-bi.png) | [DXF](previews/energisa-ac/individual-tri.dxf) · [PDF](previews/energisa-ac/individual-tri.pdf) · [PNG](previews/energisa-ac/individual-tri.png) | [PDF](../../backend/assets/modelos_norma/modelo_diagrama_norma_energisa_ac.pdf) | [0 / 0](previews/energisa-ac/audit.json) |

## Limites

Os três novos estudos e os seis do lote A compartilham o desenho de referência da mesma NDU-013. O desenho dinâmico adapta os anexos ao carimbo AutoSolar. A classificação é `conforme_texto_norma`. Os cadernos Modelo Norma mantêm os recortes dos documentos consultados, inclusive diagramas de MT, híbridos e exemplos com transformador que ficam fora do gerador validado. O desenho 013.07 tem identificação divergente no índice e no corpo e foi excluído. Os cadernos concentram-se em energia solar.

Confirmar a tensão local, o quadro de cargas, os circuitos de proteção, a entrada real e o cadastro profissional. Para projetos acima de 10 kW, conferir a planta de localização UTM, a vista frontal e os documentos assinados conforme pp. 39–40. A prova de 11,70 kWp tem inversor de 10 kW. O formato A1 foi adotado nas duas simulações sem presumir que a potência CC define o enquadramento. Não protocolar os ensaios.

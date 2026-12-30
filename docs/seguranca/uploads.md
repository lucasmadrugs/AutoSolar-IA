# Uploads do beta · item 174

## Exceção temporária de produção

Em **30/12/2026**, Lucas autorizou temporariamente uploads sem varredura antimalware para manter o beta operacional enquanto falta escolher o provedor e implementar o adaptador. Essa decisão aceita o risco de conteúdo malicioso passar pelos validadores de formato. Nenhum serviço foi contratado.

- A exceção vem desligada. Para usar o prazo inicial autorizado, definir explicitamente `UPLOAD_SCAN_EXCEPTION_UNTIL=2027-01-31` no ambiente do backend. O formato é `AAAA-MM-DD`. A data é inclusiva no horário de Brasília (`America/Sao_Paulo`). Alterar o prazo requer nova decisão registrada.
- A exceção vale somente em produção e na ausência de adaptador. A cada arquivo dispensado, o backend registra `upload_scan` com estado `exception` e emite `operations_alert` com motivo `upload_scan_exception_active` e a mesma correlação. Não há veredito `clean`. O arquivo ainda precisa passar pelas validações de tipo real, PDF passivo, limites e isolamento.
- A data é conferida em cada uso. À **00h de 01/02/2027** em Brasília, a exceção inicial expira automaticamente, sem deploy. Sem provedor, a API volta a recusar uploads com HTTP 503 e `scan_unconfigured`. Flag ausente, vazia ou inválida também mantém o bloqueio. Em staging a exceção não se aplica.
- Antes do vencimento, aprovar o provedor, validar o adaptador em ambiente isolado e retirar a flag. Se houver adaptador configurado, a varredura prevalece mesmo durante a vigência. A exceção nunca contorna uma recusa, falha, pendência ou timeout do provedor.

## Entradas

A API usa o prefixo `/api/v1`, salvo as duas operações da última linha. O limite é por arquivo. Fotos aceitam PNG, JPEG e WebP estáticos. Toda imagem tem limite de 8.000 px por dimensão e 25 MP.

| Método e rota | Conteúdo e limite |
| --- | --- |
| POST `/extraction/invoice` | Fatura PDF até 15 páginas, JPEG ou PNG, 15 MiB |
| POST `/extraction/attachment` | Anexo PDF até 120 páginas, foto, DOC ou DOCX, 15 MiB |
| POST `/projects/{project_id}/invoice/preview-merge` | Mesmo filtro de fatura |
| POST `/projects/{project_id}/beneficiaries/from-invoice` | Mesmo filtro de fatura, inclusive no processamento temporário |
| POST `/profile/upload/{asset_type}` | Logo em foto ou assinatura em PNG, 15 MiB |
| POST `/projects/{project_id}/homologation/photo/{photo_type}` | Foto de entrada ou disjuntor, 15 MiB |
| POST `/projects/{project_id}/guided-flow/upload/{doc_kind}` | 15 MiB. ART/TRT e ESS em PDF até 15 páginas no processo isolado. Demais finalidades em PDF até 120 páginas ou foto conforme a lista de cada categoria |
| POST `/equipment-library` | Datasheet e INMETRO, cada PDF até 20 MiB e 150 páginas |
| POST `/bom/catalogo/{key}/pdf` | Datasheet PDF até 20 MiB e 150 páginas |
| POST `/api/biblioteca/normas` e PUT `/api/biblioteca/normas/{doc_id}` | 30 MiB. PDF até 500 páginas, DOC, DOCX, XLS, XLSX, ODT, DWG, DXF ou ZIP |

## Controles e limites

- A API interrompe multipart acima de 41 MiB, inclusive sem tamanho declarado. O proxy pode ter teto menor. O backend exige nome simples de até 180 caracteres, extensão permitida para a finalidade e MIME correspondente. MIME ausente ou genérico também dá 415. O tipo para armazenamento deriva do conteúdo.
- A validação percorre o PDF e recusa ações externas, JavaScript, anexos incorporados, XFA, criptografia e truncamento. Preserva os bytes originais de documentos aceitos para não invalidar assinaturas. Um PDF com link ativo externo também pode ser recusado. Navegação interna simples é permitida. A verificação de formato não certifica validade jurídica.
- ZIP e contêineres Office aceitam entradas sem compressão ou Deflate, até 500 entradas, 100 MiB expandidos e razão máxima de 100 para cada entrada maior que 1 MiB. Caminhos absolutos, travessia, links simbólicos, duplicatas, arquivos cifrados, extensões de arquivos aninhados e CRC incorreto são recusados. Office tem verificação estrutural e recusa macros identificadas e vínculos externos em relacionamentos. OLE e CAD têm validação mínima. A inspeção de formato não detecta todo conteúdo malicioso.
- `PROJECT_UPLOAD_MAX_FILES=100` e `PROJECT_UPLOAD_MAX_BYTES=157286400` (150 MiB) são valores iniciais a validar com Lucas. A cota da empresa já existia e inclui rascunhos e órfãos. No beta são 300 arquivos e 500 MiB por padrão, conforme `QUOTA_FREE_MAX_FILES` e `QUOTA_FREE_MAX_STORAGE_BYTES`. A conta usa o tamanho físico cifrado. O limite por projeto vale na escrita e na promoção do rascunho. Há reconferência antes do vínculo, com reversão em caso de excesso. Falha ao reverter exige reconciliação do cofre. Essa compensação depende do inventário do provedor e não cria uma transação distribuída.
- Os arquivos privados usam UUID do servidor, escopo da empresa e criptografia já existente. A biblioteca de referências globais mantém o escopo autorizado próprio. Gravações novas usam criação exclusiva local, escrita condicional no S3 ou Supabase sem upsert. O diretório público de fichas de referência não recebe upload do usuário.
- O download exige empresa dona para obter URL assinada ou acessar o recurso por chave. A URL assinada funciona por posse até expirar (máximo 600 s). Não a repasse nem registre em logs. O download assinado padrão é anexo. A visualização privada só permite PDF passivo ou imagem raster verificada e usa sandbox, nosniff e cache privado. Conteúdo sem tipo seguro é anexo binário. A biblioteca restringe a exibição inline aos tipos previstos e entrega os demais como anexo.
- Consulte `X-Upload-Error`, `X-Upload-Scan` quando aplicável e `X-Correlation-ID`. O evento `upload_scan` traz estado, motivo e correlação. Nenhum nome de arquivo ou conteúdo é enviado ao log de varredura.

## Varredura antes da leitura e gravação

1. Lucas decide provedor, custo máximo por objeto e volume, tráfego, tratamento de dados pessoais, localização e retenção. Para serviço remoto, revisar privacidade e autorização antes de transmitir qualquer byte. O desenho atual não envia dados para terceiros.
2. Implementar um adaptador assíncrono confiável em `app.services.upload_scan.provider`. Recebe apenas os bytes limitados. Deve respeitar cancelamento e timeout próprio. O aplicativo aguarda até `UPLOAD_SCAN_TIMEOUT_SECONDS` (15 s por padrão). Ativar `UPLOAD_SCAN_REQUIRED=true` em teste local para validar o adaptador. Essa configuração local não libera produção ou staging.
3. Com adaptador ativo, somente `clean` libera a validação estrutural e possível gravação. `refused` devolve 422. `pending`, resultado desconhecido, timeout, falha e falta de configuração devolvem 503 e geram `operations_alert`. Não há fila ou liberação posterior automática. Reenviar após regularização. Em desenvolvimento e teste com exigência desligada o evento é `disabled`. Arquivos antigos não são varridos retroativamente.
4. Antes de publicar, validar em ambiente isolado com dados sintéticos, conferir os quatro resultados (limpo, recusado, pendente e indisponível), as permissões do bucket privado, colisões, custo e latência dos inventários. Conferir uma fatura, uma ART e o bloqueio de download por outra empresa. Nunca usar dados reais nessa prova.

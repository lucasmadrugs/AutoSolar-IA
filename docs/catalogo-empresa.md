# Catálogo da Empresa

Diagnóstico na base 47fe42d82115969b00444fb22ca3a42b0822c385, antes da implementação.

## Decisão

A. Reutilizar CatalogItem, BomKit e EquipmentDocument em /catalogo. O editor publica a chave module ou inverter seguida do ID do documento. A linha da empresa prevalece sobre a global em catalog_for. O documento continua a fornecer a ficha. A composição pode ser gravada sem simular uma obra.
B. Um segundo catálogo duplicaria a origem dos preços e exigiria sincronização com o BOM.
C. Ampliar apenas o editor deixaria o primeiro kit dependente de um projeto existente.

O contexto autenticado já separa empresas, assim como as consultas e políticas RLS do BOM. Usuario.role existe com admin no cadastro, mas as gravações comerciais ainda não restringem papéis. O papel de plataforma é independente. O dimensionamento aceita documentos próprios. A revisão verifica datasheet e certificado ativo compatível, com as exceções existentes do motor. O projeto congela linhas e totais ao aplicar, inclusive nulos. A proposta recebe totais e configuração, sem uma cópia independente de cada linha.

## Plano e aceite

1. Estender a linha comercial com a migração 009 reversível. Testar chaves por empresa, permissões, auditoria, preço ausente, zero e arquivamento sem romper referências.
2. Montar composição diretamente em BomKit. Validar as fichas sem preencher obra, comparar preços e verificar prévia, aplicação, conservação dos dados locais e pendência documental.
3. Expor as três áreas com os controles existentes, busca, edição em lote e ações por papel. Integrar os seletores atuais, que já suportam prévia e escolha da fonte de preços.
4. Verificar funcionalidade, segurança, integridade de dados, usabilidade e manutenção com pytest, node --test, lint, tipo, build e revisão do diff contra o PR #54. Publicar somente draft.

Antes de integrar, atualizar após #54 e também após 232–236 se entrarem antes. Repetir testes e CI. Lucas deve validar logado no preview com um kit realista. Backup manual antes de migrar. Merge e deploy manuais sob ordem explícita do Lucas.

## Revisão em cinco eixos

- Funcionalidade. Criar e editar composição direta, duplicar, escolher preços e conferir o valor aplicado. Kits de projeto anteriores preservam a edição de metadados e a substituição pela Biblioteca.
- Segurança. Conferir IDs diretos com duas empresas, gravação por papel da empresa, cabeçalhos privados e auditoria sem valores. Uma referência em uso também impede exclusão pela biblioteca técnica.
- Integridade. Comparar nulo com zero, arredondar cada linha em BRL e validar reversão e políticas no PostgreSQL. A migração 009 deve ser aplicada após a base do BOM e antes de iniciar esta versão.
- Usabilidade. Validar em larguras de 390 e 1280 px. Conferir o aviso de preços parciais e a decisão de substituir a seleção antes de aplicar.
- Manutenção. Conservar as chaves documentais, a configuração de BOM, o cálculo de MPPT e o controle de versão. A busca e a paginação são locais. Para catálogos maiores, medir o carregamento antes de introduzir paginação na API.

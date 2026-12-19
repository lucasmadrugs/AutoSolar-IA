# Criptografia de dados privados

O FastAPI usa Fernet para proteger campos do banco e novos arquivos sob
`tenants/`. Os índices de igualdade de CPF/CNPJ e de e-mail usam HMAC.
As senhas têm hash com salt e não são recuperáveis. Os identificadores
relacionais, medidas de engenharia, valores financeiros, datas e estados
do CRM continuam consultáveis. O banco inteiro e os arquivos exportados
não são cifrados por esse recurso.

## Antes de atualizar

1. Faça backup protegido do banco e do armazenamento. Guarde uma cópia da
   chave separadamente, no gerenciador de segredos da organização.
2. Use a mesma `LGPD_ENCRYPTION_KEY` privada em todas as instâncias. Em
   instalação nova use uma chave gerada por Fernet. Se já houver dados
   criptografados, preserve a chave existente. Trocar apenas a variável
   impede a leitura e invalida os índices de busca. Uma instalação legada
   com chave derivada precisa preservar a chave efetiva antes da migração.
3. Pare as versões antigas da API. A inicialização com `init_db()` amplia as
   colunas PostgreSQL, cifra os campos antigos em lotes na mesma transação
   e cria o índice de login. Reserve uma janela de manutenção. Em caso de
   erro de chave, interrompa a atualização e confira o segredo original.
4. Verifique login, pesquisa de clientes e download autorizado em homologação.
   As novas URLs temporárias passam pela API, inclusive com S3 e Supabase.
   Arquivos anteriores sem criptografia continuam legíveis. Faça um inventário
   e migre esses objetos separadamente antes de considerar o acervo protegido.
   Backups, versões antigas de objetos e cópias exportadas exigem controles próprios.

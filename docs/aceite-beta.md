# Aceites do beta

## Publicação e retorno

A 014 é uma expansão manual após a 013. Em PostgreSQL, aplicar o arquivo `backend/migrations/sql/014_legal_acceptances.sql` em transação pelo processo aprovado, com backup recente e conferência do alvo. Para SQLite local existe a variante em `backend/migrations/sql/sqlite`. A tabela fica fora dos metadados de inicialização. Não há conversão de aceites antigos nem criação no boot.

Publicar o backend antes de habilitar o novo cadastro no frontend. Clientes antigos recebem 422 e precisam atualizar a página. Sem a tabela, novos cadastros e confirmações falham, mas a consulta da conta existente permanece disponível com estado de aceite indisponível. Para reverter, voltar o código e preservar a tabela e as evidências. A versão anterior do código não exige os novos documentos, portanto suspender novos cadastros durante essa reversão. Não há script de remoção de recibos.

## O que o recibo demonstra

Cada linha identifica usuário e integradora para atribuição e isolamento, documento, versão e SHA-256 para identificar o texto, e instante UTC do servidor para ordenar os atos. O identificador HMAC do IP e o resumo do navegador de até 160 caracteres seguem o padrão de sessão para investigar contestações. São dados pessoais, não autenticação adicional. Não há IP em claro no recibo, cópia de e-mail, senha ou convite. O registro documenta a ação da conta e não comprova leitura, identidade civil, poderes de representação ou assinatura qualificada.

O cadastro exige três ações separadas, incluindo a ciência da política. A opção de publicidade continua na preferência de marketing e o contato da lista de espera tem finalidade própria. O login não representa aceite. A próxima entrada mostra um aviso persistente com as versões pendentes sem bloquear o acesso existente. A confirmação usa o usuário autenticado e confere o identificador exibido para evitar troca de conta em outra aba. Reenvios não alteram o instante original.

## Como publicar nova versão

1. Preservar a revisão anterior no histórico Git. Alterar apenas os documentos afetados em `frontend/src/legal/documents.json` e incrementar a versão de cada um.
2. Para cada documento, juntar o título e os pares de subtítulo e parágrafo na ordem exibida, separados por dois LF, sem quebra final. Calcular SHA-256 desses bytes UTF-8. Navegação, rótulo da versão e abas auxiliares ficam fora do texto.
3. Atualizar versão e digest em `CURRENT` no serviço de aceite. O navegador calcula o digest a partir do conteúdo. O servidor rejeita combinações divergentes e a chave primária impede reaproveitar a versão de um recibo com outro hash.
4. Validar as páginas, os testes de aceite e a revisão jurídica. Guardar a referência Git da publicação para poder reconstruir cada texto. Não preencher retroativamente o histórico a partir de login ou de eventos antigos de privacidade.

Antes da publicação, confirmar a identidade e a capacidade do responsável pelo beta como pessoa física, canais e dados pendentes em `landingConfig.ts`. Validar com advogado bases legais, direitos e prazos de retenção de projetos, recibos, registros antifraude e backups, incluindo o procedimento de exclusão. O vínculo por chave estrangeira preserva recibos e impede exclusão física em cascata das contas vinculadas.

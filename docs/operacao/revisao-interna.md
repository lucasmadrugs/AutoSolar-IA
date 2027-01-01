# Revisão interna do projeto · item 143

Na jornada, abra **Revisão interna** ao lado do código do projeto. A equipe da mesma integradora pode ler, comentar e aprovar a versão salva, inclusive quem criou o projeto. A confirmação identifica a versão, a pessoa e a data. A primeira aprovação da versão prevalece. É um registro interno, sem notificação externa, aceite do cliente, liberação de exportação ou homologação.

O registro não incrementa a versão. Quando a versão do projeto muda, a aprovação anterior permanece no histórico e a nova versão aguarda revisão. O vínculo usa a versão do projeto, sem congelar cadastros externos ou criar uma cópia dos documentos. Em caso de conflito, confira a versão atual antes de confirmar. **Atualizar** consulta o servidor e **Ver eventos anteriores** pagina o histórico do mais recente ao mais antigo.

A linha do tempo reúne comentários, aprovações e eventos de criação, duplicação, atualização, acompanhamento e download da proposta quando registrados na auditoria. O nome exibido é o do cadastro atual do autor. Os comentários são texto simples de até 2.000 caracteres, cifrado no banco, separado dos documentos, do backup portátil e da auditoria. A auditoria recebe a ação e a versão. A anonimização do cliente e a exclusão do projeto removem a revisão. A exclusão de uma conta pessoal remove seus registros internos, inclusive as aprovações de sua autoria.

## Preparação da versão

Em PostgreSQL, preparar backup e aplicar a [migração 018](../../backend/migrations/sql/018_project_review.sql) após a 017 e a criação de `autosolar_tenant`, antes de ativar esta versão, inclusive para os fluxos de exclusão e anonimização. A migração cria uma tabela vazia com isolamento por integradora. O SQLite de testes usa o esquema do SQLAlchemy.

A API usa `GET /api/v1/projects/{id}/review` e os POSTs `/comments` e `/approval` sob esse mesmo caminho. As escritas exigem a versão exibida, verificam posse e disponibilidade e registram o evento e a auditoria na mesma transação. A API não aceita IDs de autor ou conta enviados pelo navegador.

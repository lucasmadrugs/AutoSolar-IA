# Pausa de concessionária · item 139

## Operação

Em **Admin → Visão geral → Disponibilidade das concessionárias**, busque pelo nome, escolha **Desligar** ou **Religar** e confirme. A alteração vale para todas as empresas. Use **Atualizar** para conferir alterações feitas por outra pessoa. A área **Auditoria** mostra a ação, a data, a conta responsável e a concessionária.

O serviço consulta a pausa no banco a cada nova operação. A pausa não cancela tarefas já iniciadas nem recolhe documentos baixados. Uma tela antiga pode precisar de atualização para refletir o novo estado. A API responde com HTTP 423 e nomeia a concessionária bloqueada. Não há substituição automática por outro módulo.

Projetos pausados permanecem listados e podem ser excluídos. A abertura da jornada, a criação, o dimensionamento, a seleção de destino, a geração e as prévias específicas ficam bloqueadas. Religar remove apenas a pausa operacional. As condições de estudo, validação e acesso aos documentos continuam valendo.

## Preparação da versão

Antes de ativar esta versão em PostgreSQL, preparar backup e aplicar a [migração 017](../../backend/migrations/sql/017_utility_pauses.sql) após a 016 com a conta de serviço proprietária. A tabela é necessária nas leituras da jornada. No SQLite de testes, o esquema é criado pelo SQLAlchemy. A tabela vazia mantém todas as concessionárias disponíveis segundo suas regras atuais.

O painel consulta `GET /api/admin/utility-flags`. A escrita em `PATCH /api/admin/utility-flags/{key}` exige administrador da plataforma, proteção CSRF, chave canônica e um booleano `enabled`. A role de tenant só lê as chaves públicas pausadas. O serviço registra `ADMIN_UTILITY_DISABLED` ou `ADMIN_UTILITY_ENABLED` na mesma transação da mudança. Repetir o estado atual não cria evento. Não remova a tabela para religar uma concessionária.

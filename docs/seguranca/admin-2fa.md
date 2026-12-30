# Administração da plataforma e recuperação do 2FA

O papel `platform_admin` vale para todas as empresas. Administrar a própria empresa não concede esse acesso. Lucas decide quem recebe o papel e quando exigir 2FA. A publicação não promove usuários.

## Antes de publicar

1. Faça e verifique um backup fresco com as ferramentas da versão anterior. Proteja separadamente a chave estável `LGPD_ENCRYPTION_KEY` já usada pelo serviço. Perder essa chave também impede abrir os fatores. Confira a sincronização de hora dos servidores.
2. Após autorização, aplique manualmente [016_admin_mfa.sql](../../backend/migrations/sql/016_admin_mfa.sql) em uma transação, depois da [015 de e-mails](../../backend/migrations/sql/015_transactional_emails.sql) e **antes de iniciar o novo backend**. Siga as travas de alvo e backup. A sessão de autenticação precisa ter acesso à tabela. A role de requisições de empresa não pode lê-la. Não há DDL no boot.
3. Publique backend e frontend juntos com `ADMIN_2FA_REQUIRED=false` (padrão). Confira `/ready`, o login e o perfil. Sem a 016, a prontidão falha e o login com senha válida retorna HTTP 503 mesmo com a exigência de 2FA desligada. A partir daqui use o verificador de backup novo, que exige a 016.
4. Antes de cadastrar fatores, um rollback pode usar o [SQL reverso](../../backend/migrations/sql/down/016_admin_mfa.sql) em janela sem escritas. Com fatores ativos, o SQL recusa. Não volte a um backend que ignore os fatores. Contenha o acesso e corrija preservando os registros.

## Lucas e sócio

1. Cada pessoa, em sua conta individual, abre **Meu Perfil Técnico → Segurança → Configurar autenticador**. Digite a senha e escaneie o QR local ou informe a chave ao aplicativo. Confirme na mesma sessão em até dez minutos. Use TOTP de seis dígitos, SHA-1, período de 30 segundos. Somente o período corrente é aceito.
2. A confirmação encerra todas as sessões. Guarde os dez códigos de recuperação em cofre privado separado do celular antes de sair da tela. Eles aparecem uma vez e só os hashes ficam no banco. Aguarde o próximo código do aplicativo e teste um novo login. O 2FA de quem o configurou já vale para todo login, inclusive de integradores.
3. Lucas confirma a identidade do sócio por um segundo canal e confere o e-mail completo, a empresa e a conta que o sócio já controla. Em **Admin → Usuários**, localize a conta, escolha **Promover a admin**, confira o alvo e digite `PROMOVER`, sua própria senha e um código novo se o seu 2FA estiver ativo. A conta alterada deve entrar novamente. Confiram o acesso e a linha em **Admin → Auditoria**. Não use apenas o nome da conta como prova de identidade.
4. Para retirar o acesso de outra pessoa, escolha **Revogar acesso admin** e confirme `REVOGAR` com as mesmas provas. A revogação limpa o papel de plataforma e encerra as sessões do alvo. Autoalteração e remoção do último administrador ativo são bloqueadas. O bootstrap da CLI fica restrito a desenvolvimento ou teste local sem administrador cadastrado.
5. Só após os dois logins testados e os códigos guardados, Lucas pode decidir definir `ADMIN_2FA_REQUIRED=true` e reiniciar o backend. Verifique o acesso dos dois e a recusa de uma conta comum. A exigência retira permissões administrativas de quem ainda não cadastrou o fator, inclusive em sessões antigas. O perfil continua acessível com senha para concluir o cadastro. Desligar a exigência não apaga fatores já cadastrados.

## Recuperação do autenticador

- **Com código de reserva**. Use um dos códigos no lugar do TOTP ao entrar. Nos primeiros dez minutos dessa sessão, abra **Segurança → Trocar autenticador** e confirme a senha. Após esse prazo será necessário outro código ou o TOTP. Conclua a configuração, guarde a lista nova e teste o próximo login. A troca invalida a chave e todos os códigos anteriores. O acesso administrativo sensível continua exigindo uma nova prova.
- **Sem aparelho e sem códigos**. Acione o segundo administrador e Lucas pelo canal de incidente. Revoguem o acesso administrativo da conta afetada, mantenham a operação pela outra conta e registrem a verificação independente de identidade. Se necessário, promovam outra conta individual verificada pelo mesmo processo. Não há reset por e-mail nem chave universal. Sem outro administrador acessível, interrompa mudanças de privilégio e encaminhe ao responsável de segurança para recuperação assistida, com backup, autorização expressa e registro da intervenção. Não há desbloqueio automático para esse caso.

## Evidências e privacidade

Somente administradores da plataforma leem a trilha global em `/api/admin/audit`. Registre no incidente apenas horário, ação e IDs necessários. O painel reúne convites emitidos e revogados, concessões e revogações, mudanças de papel, ativação e recuperação de 2FA administrativo, exclusão de documento global e acesso a arquivo global pelo administrador. O acesso ao arquivo registra a entrega pelo serviço, sem nome do arquivo. Não cria acesso administrativo a arquivos privados de clientes.

O QR, o segredo, senhas e códigos não vão para a auditoria. As chaves ativa e pendente são cifradas. Uma configuração pendente expira em dez minutos, fica inutilizável e é substituída em nova tentativa. A exportação pessoal exclui os fatores e a exclusão elegível remove o registro de 2FA, preservando os recibos legais. O prazo de retenção da trilha administrativa e das cópias de segurança fica **pendente de decisão do responsável com advogado**. Não foi criada rotina de expurgo.

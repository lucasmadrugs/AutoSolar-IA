# Concessão Segura do Primeiro `platform_admin` (AutoSolar IA)

A partir da separação `P0.1`, o papel interno do tenant (`usuarios.role = "admin"`) **não** concede mais privilégios globais na plataforma (normas globais, checklists globais ou sincronização global de equipamentos).

Os privilégios globais pertencem exclusivamente à coluna `usuarios.platform_role`, sempre `NULL` em cadastros novos:

| Papel de plataforma | Permissões |
|---|---|
| `platform_admin` | Criar/editar/excluir normas globais, gerenciar regras/checklists globais, sincronizar catálogo global, conceder/revogar papéis de plataforma |
| `platform_editor` | Criar/editar normas globais, gerenciar regras globais, sincronizar catálogo global (não exclui norma global nem altera papéis) |
| `platform_support` | Leitura de suporte (sem escrita global) |
| `platform_billing` | Leitura de faturamento (sem escrita global) |

## Regras de segurança

- **Não existe endpoint público** de promoção nem e-mail/senha hardcoded no código.
- Nenhum administrador pode alterar o **próprio** `platform_role`.
- Não é possível remover ou rebaixar o **último `platform_admin` ativo**.
- Toda concessão, alteração ou revogação é gravada na tabela `audit_logs` (`PLATFORM_ROLE_GRANTED`, `PLATFORM_ROLE_CHANGED`, `PLATFORM_ROLE_REVOKED`) sem segredos nem dados pessoais desnecessários.

## Procedimento dos sócios para uma janela aprovada

1. Escolher os dois responsáveis e verificar a identidade e o controle de cada conta por canal independente. O cadastro atual ainda não comprova posse do e-mail. O cadastro normal inicia com `platform_role=NULL`. Conferir a auditoria e o identificador do usuário antes de promover.
2. Aplicar primeiro as migrações e a RLS conforme o [roteiro de operação](operacao_pr29.md). Preparar a promoção antes de publicar. O deploy futuro invalida sessões antigas sem `sid/jti` e mantém as ações globais fechadas até o primeiro bootstrap.
3. Sem shell no Render, executar a CLI no mesmo commit revisado, num executor privado temporário controlado pelos sócios com acesso autorizado ao banco por TLS. Injetar `DATABASE_URL`, `JWT_SECRET_KEY` e `LGPD_ENCRYPTION_KEY` existentes pelo gerenciador de segredos do executor. Não colocar valores em argumentos, arquivos versionados, logs ou Actions de PR. Verificar o destino sem imprimir a URL. Usar as variáveis de e-mail preenchidas pelos responsáveis, com histórico do terminal e rastreamento de comandos desativados.
4. Na raiz do projeto, com as dependências do lock instaladas, executar uma única vez a promoção inicial.

```bash
PYTHONPATH=backend python backend/scripts/manage_platform_role.py \
  --email "$EMAIL_PRIMEIRO_SOCIO" --role platform_admin --bootstrap
```

5. Verificar `PLATFORM_ROLE_GRANTED` com origem `cli_bootstrap`, renovar o login e conferir as permissões. A segunda promoção usa o primeiro administrador como ator.

```bash
PYTHONPATH=backend python backend/scripts/manage_platform_role.py \
  --email "$EMAIL_SEGUNDO_SOCIO" --role platform_admin --actor-email "$EMAIL_PRIMEIRO_SOCIO"
```

6. Conferir os dois registros de auditoria, encerrar o executor e retirar a autorização temporária. Se já houver administrador ativo, usar o fluxo com ator. Não redefinir papéis via SQL nem criar rota pública.

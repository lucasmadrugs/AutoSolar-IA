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

## Passo a passo — Conceder o primeiro `platform_admin` aos sócios

1. Cada sócio deve primeiro criar sua conta normalmente pela tela `/cadastro` (receberá `platform_role = NULL`).
2. Abra o terminal autenticado no servidor de produção (ex.: **Render Shell** do serviço `autosolar-ia`, onde `DATABASE_URL` e `LGPD_ENCRYPTION_KEY` já estão configurados).
3. Execute o comando de **bootstrap inicial** para o primeiro sócio (só funciona enquanto houver `0` `platform_admin` ativos):

```bash
cd /app
PYTHONPATH=/app/backend python /app/backend/scripts/manage_platform_role.py \
  --email "primeiro-socio@dominio.com.br" \
  --role platform_admin \
  --bootstrap
```

4. Para promover o segundo sócio (ou um `platform_editor`), use o primeiro sócio como `--actor-email` (ou chame `PUT /api/v1/platform/users/{usuario_id}/role` autenticado como `platform_admin`):

```bash
cd /app
PYTHONPATH=/app/backend python /app/backend/scripts/manage_platform_role.py \
  --email "segundo-socio@dominio.com.br" \
  --role platform_admin \
  --actor-email "primeiro-socio@dominio.com.br"
```

5. Para revogar o papel de plataforma de um usuário (preservando o acesso dele à própria empresa):

```bash
cd /app
PYTHONPATH=/app/backend python /app/backend/scripts/manage_platform_role.py \
  --email "ex-editor@dominio.com.br" \
  --role none \
  --actor-email "primeiro-socio@dominio.com.br"
```

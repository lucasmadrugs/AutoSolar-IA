# Rollback de publicação — AutoSolar IA

Procedimento para voltar a produção a uma versão anterior conhecida quando um
deploy manual no Render quebra algo. Sem segredos neste documento: nunca cole
chaves, senhas ou URLs de banco aqui, em PR ou em chat.

## Regras de ouro

1. **Merge não publica.** Auto-deploy fica desligado; só deploy manual muda a
   produção. Rollback também é manual.
2. **Backup antes de qualquer volta.** Sem backup novo confirmado, não
   restaure banco nem reverta migration.
3. **Migration não se desfaz no impulso.** O caminho padrão é correção para a
   frente (nova migration). Reverter schema só com backup confirmado e
   decisão registrada.
4. **Nunca confiar em variável exportada** para escolher banco. Confira o
   alvo explicitamente antes de qualquer comando que escreva.

## Antes de publicar (preparação que torna o rollback possível)

- [ ] Backup novo do banco feito e confirmado (data/hora anotadas).
- [ ] Migrations pendentes listadas, em ordem, com o que cada uma muda.
- [ ] Commit que vai ao ar identificado (SHA curto) e commit atual de
      produção anotado — é para ele que se volta.
- [ ] Janela combinada e quem testa logado depois do deploy.

## Quando voltar (sinais)

- Login quebrado, erro 5xx generalizado, página principal fora do ar.
- Dado errado sendo gravado ou exibido para o integrador.
- Documento/dossiê gerado incorreto de forma silenciosa.

Se o problema é pequeno e a correção é rápida e segura, corrija para a
frente. Se afeta login, dado ou documento, volte primeiro e investigue
depois, sem pressa e sem usuários pagando o custo.

## Passo a passo do rollback de código (Render)

1. Anote: horário, sintoma, commit em produção e último commit bom conhecido.
2. Faça backup novo do estado atual, mesmo quebrado — ele guarda o que foi
   gravado durante o incidente.
3. No Render, serviço principal `autosolar-ia`: abra o histórico de deploys
   e dispare **deploy manual do commit bom anterior** (rollback para o
   deploy anterior conhecido). Não ligue auto-deploy para "resolver".
4. Aguarde o deploy ficar **live**. Deploy iniciado não é deploy no ar.
5. Verifique (seção abaixo). Só declare "voltou" com a verificação completa.
6. Registre o incidente: causa, commits envolvidos, horário da volta e o que
   falta corrigir antes de tentar publicar de novo.

## Migrations no rollback

- Código antigo com schema novo costuma ser o estado seguro: **não reverta
  migration só porque o código voltou**.
- Se a migration nova é a causa (coluna/tabela quebrando a versão antiga):
  1. Confirme o backup pré-publicação e o backup do incidente.
  2. Prefira uma **migration corretiva para a frente** que torne o schema
     compatível com o código antigo.
  3. Restaurar o backup pré-publicação é o último recurso: apaga tudo que
     foi gravado depois dele. Só com decisão explícita do responsável,
     avisando quem usa o beta, e com o backup do incidente guardado para
     recuperar o que der.
- Nunca rode migration apontando para produção "para testar". Alvo sempre
  explícito e descartável em teste.

## Verificação depois da volta

- [ ] Site responde 200 e mostra a versão esperada (conteúdo, não só status).
- [ ] `/health` responde; `/ready` confere banco/dependências quando aplicável.
- [ ] Login real funciona (captcha e sessão).
- [ ] Abrir um projeto existente e gerar um documento de teste.
- [ ] Logs do Render sem erro repetindo após a volta.
- [ ] Quem usa o beta avisado, se houve impacto.

## Depois do incidente

- A correção entra por branch e PR com CI verde, como qualquer mudança.
- Nova publicação repete a preparação completa: backup, migrations listadas,
  commit anotado, deploy manual, teste logado.
- Atualize o checklist somente com evidência: mergeado não é publicado, e
  publicado não é validado.

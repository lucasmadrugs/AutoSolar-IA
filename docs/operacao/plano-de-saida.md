# Plano de saída — Render e Supabase (item 186)

Objetivo: conseguir sair do Render (hospedagem) e do Supabase (banco/armazenamento)
sem perder dados, sem inventar fornecedor nem preço. O destino é decisão do Lucas
na hora da migração; este documento é o roteiro, não a escolha.

## Princípio
Nada de lock-in silencioso: código no GitHub, banco PostgreSQL padrão, arquivos
exportáveis e segredos rotacionáveis. Se uma peça só funciona num fornecedor,
isso deve estar nomeado aqui.

## Inventário do que sairia
- Aplicação: imagem Docker do repositório (backend + frontend), sem serviço
  proprietário do Render no caminho crítico.
- Banco: PostgreSQL no Supabase, migrations versionadas no repositório.
- Arquivos: Biblioteca e uploads no armazenamento do Supabase.
- Segredos: variáveis de ambiente do serviço (nunca no repositório).
- DNS/domínio: quando houver domínio próprio, registros apontando para o serviço.

## Exportar os dados (antes de qualquer troca)
1. Backup completo do banco com a ferramenta padrão do PostgreSQL (`pg_dump`)
   e conferência de restauração em banco descartável — backup sem teste de
   restauração não conta.
2. Exportação dos arquivos armazenados (Biblioteca/uploads) com lista de
   conferência: quantidade e tamanho batendo com a origem.
3. Exportação pela aba Backup e Dados da conta, como conferência adicional do
   que o integrador enxerga.
4. Guardar as exportações fora do fornecedor atual, com data e commit anotados.

## Subir no destino
1. Provisionar PostgreSQL compatível e restaurar o dump; rodar migrations até a
   versão do commit que vai ao ar.
2. Subir a mesma imagem Docker do commit aprovado, com as variáveis de ambiente
   recriadas no destino (valores novos onde couber, ver rotação).
3. Apontar o armazenamento de arquivos para o novo local e conferir downloads
   reais de documentos e editáveis com direito pago.
4. Teste logado completo no endereço temporário do destino antes de virar a chave:
   login, projeto, documento exportado, dossiê.

## DNS e virada
1. Reduzir o TTL dos registros com antecedência, quando houver domínio próprio.
2. Virar os registros para o destino em janela combinada, mantendo o serviço
   antigo no ar durante a propagação.
3. Conferir certificado HTTPS, login e cookies no domínio final.
4. Só desligar o serviço antigo depois da conferência completa e de um período
   de observação combinado.

## Rotação de segredos na saída
- Trocar, no destino, tudo que o fornecedor antigo conheceu: senha/URL do banco,
  segredo de sessão/JWT, chave de criptografia de dados pessoais (com plano de
  recifragem ou dupla leitura — nunca trocar sem migrar o que já está cifrado),
  chaves de APIs externas e credenciais de e-mail.
- Revogar acessos e chaves no fornecedor antigo após a virada confirmada.
- Nunca colar segredo em documento, chat ou commit durante a migração.

## O que não fazer
- Não apagar banco/armazenamento antigo no impulso: saída confirmada primeiro,
  exclusão depois, com decisão explícita.
- Não migrar sem backup testado nem em véspera de compromisso com cliente.
- Não prometer prazo/preço de destino sem cotação real na época.

## Pendências nomeadas
- Destino e custo: decisão futura do Lucas, sem fornecedor presumido aqui.
- Domínio próprio ainda não existe; a seção de DNS vale quando existir.
- E-mail transacional segue desligado até domínio/remetente definidos; na saída,
  recriar SPF/DKIM/DMARC no destino antes de ligar.

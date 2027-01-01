# Direito de imagem e depoimentos — regra interna e minuta de autorização

Documento interno da AutoSolar IA (checklist item 14), criado em
2026-12-31 a partir da `main` em `c53f36d`.

**Isto é uma minuta interna de trabalho, não um parecer jurídico e não um
contrato pronto.** Antes de usar qualquer autorização com um cliente real,
o texto precisa de revisão de um advogado. Este documento também não
define empresa controladora, encarregado (DPO) nem canal oficial de
privacidade — esses dados seguem pendentes de decisão dos sócios, como já
registrado em `docs/privacidade/rastreamento-e-cookies.md`.

## Regra central

**Nenhum depoimento, foto, nome, logo ou caso de cliente/integradora é
publicado sem autorização prévia, específica e registrada de quem tem o
direito de autorizar.**

- Usar a plataforma, participar do beta fechado, receber uma concessão ou
  elogiar em conversa **não** é autorização de uso de imagem ou depoimento.
- Silêncio não é autorização. Autorização verbal em ligação não basta:
  precisa ficar registrada de forma que possa ser mostrada depois
  (documento assinado ou aceite eletrônico com data, texto e identidade
  de quem aceitou).
- Na dúvida se algo identifica uma pessoa ou empresa, tratar como se
  identificasse e pedir autorização — ou não publicar.

## O que exige autorização

- Foto ou vídeo de pessoa identificável (integrador, sócio, funcionário,
  cliente final dele).
- Nome da pessoa, cargo e empresa, juntos ou separados, quando ligam a
  pessoa à AutoSolar IA.
- Depoimento em texto, áudio ou vídeo, inclusive frase curta extraída de
  conversa, e-mail ou mensagem.
- Logo, nome comercial ou marca da integradora, em qualquer página,
  apresentação ou proposta.
- Captura de tela, projeto, documento ou resultado que identifique a
  integradora ou o cliente final dela (nome, CNPJ, endereço, unidade
  consumidora, valores).
- Caso de uso com números (tempo economizado, projetos aprovados,
  faturamento), mesmo sem foto: se der para identificar de quem é, exige
  autorização; se não der, os números ainda precisam ser verdadeiros e
  conferíveis.

Foto de equipe ou de terceiros: cada pessoa identificável autoriza a
própria imagem. Logo da empresa: quem autoriza precisa ter poder para
representar a empresa — confirmar cargo/poder, não aceitar assinatura de
quem não pode responder pela marca.

## Base legal (para a revisão jurídica confirmar)

- Imagem, nome e voz são protegidos como direitos da personalidade
  (Constituição Federal, art. 5º, X; Código Civil, art. 20), e o uso
  comercial sem autorização pode gerar dever de indenizar mesmo sem
  prejuízo provado.
- Nome, foto, voz e depoimento de pessoa natural são dados pessoais na
  LGPD (Lei nº 13.709/2018). A base adequada para divulgação publicitária
  é o **consentimento** (art. 7º, I), que precisa ser livre, informado,
  inequívoco e para finalidade determinada (art. 8º), revogável a qualquer
  momento (art. 8º, § 5º).
- Consentimento para usar a plataforma ou aceitar os termos do beta é
  outra finalidade e **não** cobre divulgação. Autorização de imagem e
  depoimento é um aceite separado, nunca pré-marcado e nunca condição
  para usar o serviço ou manter uma concessão.

Estas referências orientam a minuta abaixo; a redação final e a forma de
coleta do aceite são decisão da revisão jurídica.

## Conteúdo mínimo de uma autorização válida

Uma autorização só é aceita internamente se deixar claro:

1. **Quem autoriza**: nome completo, empresa e cargo; para logo/marca,
   declaração de que tem poder para autorizar pela empresa.
2. **O que autoriza**: o depoimento exato (texto anexo ou transcrito), a
   foto/vídeo identificado, o logo, o nome/cargo exibidos.
3. **Onde pode aparecer**: canais nomeados (por exemplo, landing page,
   redes sociais da AutoSolar IA, apresentação comercial, proposta).
   Canal novo fora da lista exige autorização nova.
4. **Por quanto tempo**: prazo definido ou "até revogação", nunca
   presumido como eterno sem estar escrito.
5. **Edição**: se pode cortar/resumir o depoimento e ajustar a foto, sem
   mudar o sentido. Depoimento editado que muda o sentido é proibido,
   mesmo com autorização genérica de edição.
6. **Contrapartida**: gratuita ou qual é (desconto, concessão, pagamento).
   Se houver contrapartida, ela fica escrita — depoimento "espontâneo"
   que na verdade foi pago ou trocado não pode ser apresentado como
   espontâneo.
7. **Revogação**: como a pessoa revoga (canal) e o que acontece depois
   (retirada dos canais sob controle da AutoSolar IA; material já
   impresso ou compartilhado por terceiros não é recolhível, e isso deve
   estar dito antes, não depois).
8. **Data e registro**: data, assinatura ou aceite eletrônico registrado,
   e onde o registro fica guardado.

## Proibições

- Inventar depoimento, atribuir frase a quem não disse, ou montar
  "depoimento" a partir de conversa sem a pessoa aprovar o texto final.
- Publicar logo de integradora sugerindo parceria, certificação,
  homologação ou endosso que não existe.
- Usar resultado ou número que prometa aprovação em concessionária,
  retorno financeiro ou economia garantida — nem na boca do cliente.
  Depoimento não pode dizer o que a própria AutoSolar IA não pode prometer.
- Publicar dado do cliente final da integradora (nome, endereço, conta de
  luz, projeto) só com autorização da integradora: o dado é de outra
  pessoa, e a autorização precisa ser dela ou ter base própria validada.
- Reaproveitar foto/depoimento autorizado para uma finalidade em outra
  (por exemplo, do site para anúncio pago) sem autorização que cubra o
  novo uso.
- Condicionar acesso ao beta, concessão ou desconto à autorização de
  imagem. Se houver troca, ela é explícita e separada (item 6 acima).

## Processo interno antes de publicar

1. Pedir a autorização com o texto/foto/logo exatos que serão publicados,
   já no contexto (mostrar como vai aparecer, quando possível).
2. Registrar a autorização fora do repositório de código, em local de
   acesso restrito aos sócios **[definir onde]**, com data e canal
   coberto. O repositório guarda a regra, não o documento assinado com
   dados pessoais.
3. Antes de publicar, conferir: autorização existe, cobre este canal e
   este conteúdo, está dentro do prazo e não foi revogada.
4. Revogação recebida: retirar dos canais sob nosso controle no prazo que
   os sócios definirem **[definir prazo]** e registrar a retirada (data e
   canais). Não discutir a revogação com a pessoa nem pedir justificativa.
5. Sem autorização localizada, o material sai do ar até ela aparecer —
   o ônus de provar a autorização é de quem publica.

## Minuta curta de autorização (revisar com advogado antes do uso)

> **Autorização de uso de imagem, nome, depoimento e marca — minuta**
>
> Eu, [nome completo], [cargo] da [empresa, CNPJ se aplicável], declaro
> que tenho poder para autorizar o uso abaixo, inclusive em nome da
> empresa quanto ao seu logo/marca.
>
> Autorizo a AutoSolar IA a usar, de forma [gratuita / mediante a
> contrapartida descrita em ___]:
>
> - meu nome e cargo: [como devem aparecer];
> - minha imagem na foto/vídeo identificado em anexo: [identificação];
> - o depoimento transcrito em anexo, que li e aprovei na forma final;
> - o logo da empresa fornecido por mim: [identificação do arquivo].
>
> Finalidade e canais: divulgação da AutoSolar IA em [landing page /
> redes sociais / apresentação comercial / proposta — listar só os
> canais autorizados]. Não autorizo uso fora desses canais nem edição
> que altere o sentido do depoimento.
>
> Prazo: [data final / até revogação]. Posso revogar esta autorização a
> qualquer momento pelo canal [canal oficial — definir], e a AutoSolar
> IA retirará o material dos canais sob seu controle em até [prazo —
> definir], sem que isso apague material já impresso ou compartilhado
> por terceiros.
>
> [Cidade], [data]. [Assinatura ou registro de aceite eletrônico]

Campos entre colchetes são decisão dos sócios e da revisão jurídica —
nenhum deles deve ser preenchido com dado presumido.

## Pendências antes do primeiro uso real

- [ ] Revisão da minuta por advogado e forma válida de coleta do aceite.
- [ ] Empresa controladora, encarregado (DPO) e canal oficial de
      privacidade definidos (pendência já registrada nos documentos de
      privacidade) — o canal de revogação depende disso.
- [ ] Prazo interno de retirada após revogação, definido pelos sócios.
- [ ] Local restrito de guarda das autorizações, definido pelos sócios.
- [ ] Conferir se já existe algum depoimento, foto ou logo publicado sem
      autorização registrada; se existir, regularizar ou retirar.

// Antes de publicar, preencha apenas dados oficiais. Campos vazios ficam ocultos.
// Para demonstrações, informe uma URL, WhatsApp (com DDI e DDD, só números)
// ou e-mail, nessa ordem de preferência. O acesso ao beta começa pela lista de espera.
export const landingConfig = {
  login: "/login",
  dashboard: "/dashboard",
  cadastro: "/cadastro",
  cta: "Solicitar convite",
  ofertaInicial: "Beta fechado por convite. Primeiro projeto grátis somente em PDF com identidade travada. DXF editável nos projetos pagos ou com concessão, assim como o Excel do memorial e os demais arquivos editáveis. O escopo validado varia por concessionária.",
  demonstracao: "",
  whatsapp: "",
  email: "",
  // Identifique o controlador e valide o canal de direitos antes da publicação.
  razaoSocial: "",
  emailPrivacidade: "",
  encarregado: "",
  cnpj: "",
  termos: "/termos-de-uso",
  privacidade: "/politica-de-dados",
  descricao: "Engenharia fotovoltaica de precisão para integradoras e responsáveis técnicos no Brasil.",
  // Use o preço completo com moeda e periodicidade. Publique só depoimentos autorizados.
  planos: [] as { nome: string; preco: string; href: string }[],
  depoimentos: [] as { texto: string; autor: string; empresa: string }[],
};

const config = landingConfig;
export const contato = config.demonstracao ||
  (config.whatsapp && `https://wa.me/${config.whatsapp}`) ||
  (config.email && `mailto:${config.email}`);

export const acesso = {
  href: "/lista-de-espera",
  label: config.cta,
};

// Rotulo do CTA principal sempre combinando com o destino de `acesso`.
export const ctaPrincipal = acesso.label;

export const navegacao = [
  ["Solução", "#solucao"],
  ["Entregáveis", "#entregaveis"],
  ["Como funciona", "#como-funciona"],
  ["Concessionárias", "#concessionarias"],
  ["FAQ", "#faq"],
];

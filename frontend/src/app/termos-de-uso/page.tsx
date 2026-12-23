import Link from "next/link";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { landingConfig } from "@/components/landing/landingConfig";
import { StatusAlert } from "@/components/ui/status-alert";

export const metadata = {
  title: "Termos de Uso em revisão | AutoSolar IA",
  description: "Minuta das condições de uso da plataforma de engenharia fotovoltaica AutoSolar IA.",
  robots: { index: false },
};

const clauses = [
  {
    title: "A quem se aplicam estes termos",
    text: "Estes termos tratam da relação entre o fornecedor do AutoSolar IA e os profissionais e empresas que usam a plataforma para elaborar e acompanhar projetos fotovoltaicos no Brasil. Quem cadastra uma integradora deve ter autorização para representá-la. A contratação da instalação pelo cliente final é uma relação separada entre ele e a integradora.",
  },
  {
    title: "Conta e uso autorizado",
    text: "Mantenha os dados de cadastro atualizados, proteja suas credenciais e restrinja o acesso às pessoas autorizadas. Comunique suspeitas de uso indevido assim que identificá-las. É proibido acessar dados de outra empresa sem autorização, falsificar documentos ou assinaturas, contornar limites de uso ou interferir na operação do serviço.",
  },
  {
    title: "Primeiro projeto grátis",
    text: "O primeiro projeto é gratuito. A oferta refere-se ao uso da plataforma. Custos de equipamentos, serviços profissionais, registros em conselhos e taxas de terceiros ficam fora da oferta. A gratuidade, por si só, não autoriza cobranças futuras.",
    note: "A definir antes do lançamento — critério de elegibilidade por profissional ou empresa, etapa que consome o benefício, tratamento de revisões e exclusões e documentos incluídos na exportação gratuita.",
  },
  {
    title: "Contratação, cobrança e cancelamento",
    text: "Antes de contratar uma modalidade paga, o usuário deverá receber as condições de preço, limites, periodicidade, renovação, cancelamento e reembolso. Qualquer cobrança dependerá de contratação expressa. O encerramento de uma conta e o cancelamento de uma assinatura são pedidos distintos. Permanecem assegurados os direitos legais de arrependimento e restituição quando aplicáveis.",
    note: "A definir antes de oferecer planos pagos — canais de atendimento, prazos de cancelamento, efeitos sobre o período já pago e regras de reembolso.",
  },
  {
    title: "Faturas, inteligência artificial e cálculos",
    text: "A integradora deve conferir os dados inseridos e ter autorização ou outra base legal adequada para tratar os dados dos clientes. Quando habilitada, a leitura automática pode enviar à OpenAI os primeiros 5.000 caracteres do texto extraído da fatura, inclusive dados pessoais. A extração pode conter erros. Confira a unidade consumidora, a tarifa, a classe e o consumo antes de calcular. O dimensionamento usa regras determinísticas e depende da qualidade dos dados e das premissas adotadas.",
  },
  {
    title: "Revisão técnica e homologação",
    text: "Antes da execução ou do protocolo, o profissional habilitado deve verificar as condições do local, o dimensionamento, as proteções, os diagramas, o memorial e as exigências vigentes da distribuidora. A geração de um documento ou a inclusão de uma imagem de assinatura não substitui a revisão, a assinatura válida nem o registro da ART ou do TRT no conselho competente, quando exigido. A distribuidora decide sobre a aprovação e pode solicitar ajustes.",
  },
  {
    title: "Propostas e estimativas financeiras",
    text: "As projeções de geração, economia e prazo de retorno dependem de fatores como irradiação, tarifas, tributos, consumo e desempenho dos equipamentos. Os resultados reais podem variar. Cabe à integradora revisar as premissas e explicar as condições comerciais ao cliente antes de apresentar a proposta.",
  },
  {
    title: "Direitos sobre o software e os documentos",
    text: "O fornecedor e seus licenciantes mantêm os direitos sobre o software, a marca e os modelos da plataforma. O acesso permite utilizar o serviço na atividade profissional contratada. É vedado revender o acesso ou distribuir o código sem autorização, ressalvadas as permissões legais. A integradora conserva seus direitos sobre os materiais enviados e pode editar e entregar os documentos gerados para seus projetos, respeitados os direitos de terceiros.",
  },
  {
    title: "Privacidade e dados dos clientes",
    text: "A integradora define as finalidades do tratamento dos dados de seus clientes e deve informá-los sobre o uso desses dados. O AutoSolar IA processa os dados dos projetos conforme as instruções legítimas da integradora e toma decisões próprias sobre a gestão de contas e a segurança do serviço. Envie apenas os dados necessários e proteja também os arquivos que exportar.",
  },
  {
    title: "Disponibilidade e responsabilidades",
    text: "Manutenções, falhas de conexão ou indisponibilidade de provedores externos podem interromper o serviço. Guarde cópias seguras dos documentos essenciais e considere os prazos da distribuidora ao planejar o protocolo. Cada parte responde por seus atos e omissões nos limites da legislação aplicável. A revisão pelo profissional não afasta a responsabilidade legal do fornecedor por falhas do serviço.",
  },
  {
    title: "Suspensão e encerramento da conta",
    text: "Em caso de fraude, risco à segurança ou violação destes termos, o fornecedor poderá restringir o acesso de forma proporcional, informando o motivo e permitindo esclarecimentos quando possível. O usuário poderá solicitar o encerramento da conta. Antes de encerrar, exporte os documentos que precisa manter. O tratamento dos dados remanescentes seguirá a Política de Privacidade e as obrigações legais aplicáveis.",
  },
  {
    title: "Alterações e legislação aplicável",
    text: "A versão definitiva deverá identificar o fornecedor, os canais de contato e a data de vigência. Alterações relevantes serão comunicadas antes de entrar em vigor, com novo aceite quando necessário. Aplica-se a legislação brasileira, respeitadas as regras legais de competência e os direitos do consumidor quando aplicáveis.",
  },
];

export default function TermsPage() {
  return (
    <main className="min-h-screen bg-[var(--surface-subtle)] px-5 py-8 sm:px-8 sm:py-14">
      <div className="surface-sheet mx-auto max-w-3xl p-6 sm:p-10">
        <Link
          href="/"
          className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1"
          aria-label="AutoSolar IA — página inicial"
        >
          <AutoSolarLogo variant="light" className="h-8 w-auto" />
        </Link>

        <article className="mt-8 text-[var(--ink)]">
          <header className="mb-8 space-y-4">
            <p className="font-mono text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
              Minuta · Versão 0.1
            </p>
            <h1 className="font-sans text-3xl font-bold tracking-[-0.03em] text-[var(--ink)] sm:text-4xl">
              Termos de Uso
            </h1>
            <StatusAlert
              severity="warning"
              severityLabel="Minuta"
              title="Documento em revisão, sem vigência contratual"
              description="A criação de conta não implica aceite desta minuta."
            />
          </header>

          {clauses.map(({ title, text, note }, index) => (
            <section
              key={title}
              className="border-t border-[var(--border)] py-6 print:break-inside-avoid"
            >
              <h2 className="flex items-baseline gap-3 font-sans text-lg font-semibold text-[var(--ink)] sm:text-xl">
                <span className="font-mono text-sm font-medium tabular-nums text-[var(--ink-muted)]">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <span>{title}</span>
              </h2>
              <p className="mt-3 text-sm leading-7 text-[var(--ink-muted)] sm:text-[15px]">
                {text}
              </p>
              {note && (
                <p className="mt-3 rounded-[var(--radius-control)] border border-[var(--warning-border)] bg-[var(--warning-bg)] px-3.5 py-2.5 text-sm leading-6 text-[var(--warning-text)]">
                  {note}
                </p>
              )}
              {title === "Privacidade e dados dos clientes" && (
                <Link
                  href={landingConfig.privacidade}
                  className="app-focus mt-2 inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1 text-sm font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] decoration-2 underline-offset-4 hover:text-[var(--amber-700)]"
                >
                  Consultar a Política de Privacidade
                </Link>
              )}
            </section>
          ))}
        </article>

        <div className="mt-4 border-t border-[var(--border)] pt-4 print:hidden">
          <Link
            href="/"
            className="app-focus inline-flex min-h-11 items-center rounded-[var(--radius-stamp)] px-1 text-sm font-semibold text-[var(--ink)] underline decoration-[var(--amber-600)] decoration-2 underline-offset-4 hover:text-[var(--amber-700)]"
          >
            Voltar ao início
          </Link>
        </div>
      </div>
    </main>
  );
}

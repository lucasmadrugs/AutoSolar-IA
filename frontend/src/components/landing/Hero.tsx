import { Button } from "@/components/ui/button";
import { acesso, ctaPrincipal, landingConfig } from "./landingConfig";
import { DemoButton, ProjectDemo } from "./ProjectDemo";
import { ProjectPreview } from "./ProjectPreview";
import s from "./landing.module.css";

export function StartButton({ hasSession }: { hasSession: boolean }) {
  return (
    <Button asChild className={`${s.action} ${s.primary}`}>
      <a href={hasSession ? landingConfig.dashboard : acesso.href}>
        {hasSession ? "Acessar painel" : ctaPrincipal}
      </a>
    </Button>
  );
}

export function Hero({ hasSession, totalConcessionarias }: { hasSession: boolean; totalConcessionarias: number }) {
  return (
    <section className={s.hero} aria-labelledby="titulo">
      <ProjectDemo hasSession={hasSession}>
        <div className={`${s.container} ${s.heroGrid}`}>
          <div>
            <h1 id="titulo">O auxiliador do integrador solar, da fatura ao <span>dossiê.</span></h1>
            <p className={s.lead}>
              A AutoSolar IA otimiza o tempo e o gasto de montar cada projeto: os dados nascem uma vez e viram proposta, memorial, diagrama unifilar e dossiê para você revisar, anexar a ART/TRT emitida no conselho e protocolar. A aprovação continua sendo decisão da distribuidora.
            </p>
            <div className={s.actions}>
              <StartButton hasSession={hasSession} />
              <DemoButton className={`${s.action} ${s.secondary}`}>
                Ver projeto de exemplo
              </DemoButton>
            </div>
            {!hasSession && landingConfig.ofertaInicial && (
              <p className={s.offerNote}>{landingConfig.ofertaInicial}{" "}
                <a className="font-semibold underline" href={landingConfig.cadastro}>Já tenho convite</a></p>
            )}
            <ul className={s.proof}>
              <li>Diagramas em PDF</li>
              <li>Lei 14.300<span> e REN 1.000</span></li>
              <li><div>{totalConcessionarias} concessionárias mapeadas<br />Mapeamento não é validação.</div></li>
            </ul>
          </div>
          <ProjectPreview />
        </div>
      </ProjectDemo>
    </section>
  );
}

const pillars = [
  {
    title: "",
    text: "Concessionárias mapeadas. Isso não garante um dossiê validado.",
    drawing: <>
      <path d="M9 44 20 5h8l11 39M10 41l24-15-16-11M38 41 14 26l16-11" />
      <path stroke="var(--amber-600)" d="M7 18v-4l12-4m22 8v-4l-12-4M3 30v-5l13-4m29 9v-5l-13-4M7 14h34M3 25h42" />
    </>,
  },
  {
    title: "Python",
    text: "Cálculos elétricos determinísticos",
    drawing: <>
      <path d="M13 32H9C0 32 0 13 9 13h15m-11 0V9q0-6 11-6t11 6v9q0 6-6 6H19q-6 0-6 6v2Z" />
      <circle cx="19" cy="8.5" r="1" />
      <g stroke="var(--amber-600)" transform="rotate(180 24 24)">
        <path d="M13 32H9C0 32 0 13 9 13h15m-11 0V9q0-6 11-6t11 6v9q0 6-6 6H19q-6 0-6 6v2Z" />
        <circle cx="19" cy="8.5" r="1" />
      </g>
    </>,
  },
  {
    title: ".DXF",
    text: "Editável em projeto pago ou com concessão",
    drawing: <>
      <path d="M8 6q0-3 3-3h17l12 12v27q0 3-3 3H11q-3 0-3-3ZM28 3v12h12" />
      <g stroke="var(--amber-600)"><circle cx="24" cy="28" r="6" /><path d="M24 18v20M14 28h20" /></g>
    </>,
  },
  {
    title: "Isolado",
    text: "Arquivos e dados de clientes só da sua integradora",
    drawing: <>
      <path d="M24 3q6 5 18 7v12q0 14-18 23Q6 36 6 22V10q12-2 18-7Z" />
      <g stroke="var(--amber-600)">
        <rect x="17" y="21" width="14" height="11" rx="2" />
        <path d="M20 21v-3a4 4 0 1 1 8 0v3M24 25v3" />
      </g>
    </>,
  },
];

export function Pillars({ totalConcessionarias }: { totalConcessionarias: number }) {
  const items = pillars.map((pillar, i) =>
    i === 0 ? { ...pillar, title: String(totalConcessionarias) } : pillar,
  );
  return (
    <section className={s.strip} aria-label="Diferenciais técnicos">
      <ul className={`${s.container} ${s.pillars}`}>
        {items.map(({ title, text, drawing }) => (
          <li key={title}>
            <svg viewBox="0 0 48 48" aria-hidden fill="none" stroke="currentColor" strokeWidth="2"
              strokeLinecap="round" strokeLinejoin="round">{drawing}</svg>
            <div><strong>{title}</strong><p>{text}</p></div>
          </li>
        ))}
      </ul>
    </section>
  );
}

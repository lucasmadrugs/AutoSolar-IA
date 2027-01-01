"use client";

import { createContext, useContext, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, Calculator, ChartNoAxesCombined, FileSignature, Files, ScanLine, Waypoints, X, ZoomIn, ZoomOut } from "lucide-react";

import { Diagram } from "./Diagram";
import { DataRows, Dossier, Invoice, Projection } from "./Examples";
import { acesso, landingConfig } from "./landingConfig";
import s from "./landing.module.css";
import d from "./projectDemo.module.css";

function DiagramSheet() {
  const [zoomed, setZoomed] = useState(false);
  const Icon = zoomed ? ZoomOut : ZoomIn;
  return (
    <div className={d.sheet}>
      <div className={d.tools}>
        <button type="button" aria-controls="prancha-demo" onClick={() => setZoomed(!zoomed)}>
          <Icon aria-hidden />{zoomed ? "Ajustar à tela" : "Ampliar prancha"}
        </button>
        {zoomed && <span>Role para ver os detalhes</span>}
      </div>
      <div id="prancha-demo" role="region" aria-label="Prancha do projeto"
        className={`${s.blueprint} document-paper ${zoomed ? d.zoomed : ""}`} data-document-paper="true" tabIndex={zoomed ? 0 : undefined}>
        <Diagram id="demo" />
      </div>
    </div>
  );
}

const stages = [
  {
    label: "Fatura", Icon: ScanLine,
    title: "Confira os dados da conta de energia",
    text: "No beta fechado, o integrador digita e confere o consumo, a tarifa e a classe da unidade. Quando disponível, a leitura assistida é manual.",
    visual: <Invoice />,
  },
  {
    label: "Cálculo", Icon: Calculator,
    title: "Revise os cálculos elétricos",
    text: "O motor em Python calcula a corrente, os cabos e as proteções. O exemplo usa rede trifásica de 380 V e fator de potência unitário.",
    visual: <DataRows rows={[
      ["Potência do arranjo", "10,54 kWp"],
      ["Inversor", "10,0 kW"],
      ["Corrente CA", "15,19 A"],
      ["Disjuntor", "40 A"],
      ["Cabo CA", "10 mm²"],
      ["Queda de tensão", "0,54%"],
    ]} />,
  },
  {
    label: "Proposta", Icon: ChartNoAxesCombined,
    title: "Apresente o prazo de retorno",
    text: "A proposta em PDF relaciona custos, geração e economia estimada. O prazo de retorno muda com a tarifa, o consumo e as regras de compensação da Lei 14.300.",
    visual: <Projection />,
  },
  {
    label: "ART", Icon: FileSignature,
    title: "Copie os dados para o CREA/CFT",
    text: "O espelho reúne os dados do projeto e do perfil técnico. O profissional emite a ART/TRT no conselho, anexa o PDF e compara os dados.",
    visual: <DataRows rows={[
      ["Documento", "Dados para emissão"],
      ["Projeto", "AS-2026-0001"],
      ["Atividade", "Projeto elétrico"],
      ["Potência instalada", "10,0 kW CA"],
      ["Situação", "Em revisão"],
    ]} />,
  },
  {
    label: "Unifilar .DXF", Icon: Waypoints,
    title: "Verifique a conexão com a rede",
    text: "Siga o circuito do arranjo até a rede. O arquivo .DXF editável exige projeto pago ou concessão.",
    visual: <DiagramSheet />,
  },
  {
    label: "Memorial", Icon: Files,
    title: "Revise o dossiê antes de protocolar",
    text: "Após exportar o dossiê em .ZIP, cabe ao integrador revisar o memorial e os anexos exigidos e protocolar o pedido junto à distribuidora.",
    visual: <Dossier />,
  },
];

const OpenDemo = createContext<(step: number) => void>(() => {});

export function DemoButton({ children, step = 0, className, label }: {
  children: ReactNode; step?: number; className: string; label?: string;
}) {
  const open = useContext(OpenDemo);
  return (
    <button type="button" className={className} aria-label={label} aria-haspopup="dialog" onClick={() => open(step)}>
      {children}
    </button>
  );
}

export function DemoPipeline() {
  return (
    <ol aria-label="Explorar as etapas do projeto" className={s.pipeline}>
      {stages.map(({ label, Icon }, i) => (
        <li key={label}>
          <DemoButton className={s.stage} step={i} label={`Ver etapa de ${label}`}>
            <Icon aria-hidden />{label}
          </DemoButton>
        </li>
      ))}
    </ol>
  );
}

export function ProjectDemo({ children, hasSession }: { children: ReactNode; hasSession: boolean }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const body = useRef<HTMLDivElement>(null);
  const nextButton = useRef<HTMLButtonElement>(null);
  const closing = useRef(false);
  const closeTimer = useRef<number | undefined>(undefined);
  const [index, setIndex] = useState<number | null>(null);
  const [dir, setDir] = useState<"next" | "prev">("next");
  const [isClosing, setIsClosing] = useState(false);
  const stage = index == null ? null : stages[index];

  useEffect(() => () => window.clearTimeout(closeTimer.current), []);

  function goTo(i: number) {
    body.current?.scrollTo(0, 0);
    setDir(index == null || i >= index ? "next" : "prev");
    setIndex(i);
  }

  function open(i: number) {
    const el = dialog.current;
    if (!el) return;
    if (closing.current) {
      // Reabertura durante a saída: cancela o fechamento e troca a etapa.
      window.clearTimeout(closeTimer.current);
      closing.current = false;
      setIsClosing(false);
      goTo(i);
      return;
    }
    goTo(i);
    if (!el.open) {
      // Um frame para a etapa montar antes de o dialog medir a altura.
      requestAnimationFrame(() => {
        if (!el.open && !closing.current) el.showModal();
      });
    }
  }

  function closeDemo() {
    const el = dialog.current;
    if (!el?.open || closing.current) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      el.close();
      return;
    }
    closing.current = true;
    setIsClosing(true);
    closeTimer.current = window.setTimeout(() => el.close(), 150);
  }

  return (
    <>
      <OpenDemo.Provider value={open}>{children}</OpenDemo.Provider>
      <dialog
        ref={dialog}
        className={`${d.dialog} ${isClosing ? d.isClosing : ""}`}
        aria-labelledby="demo-title"
        onClose={() => {
          window.clearTimeout(closeTimer.current);
          closing.current = false;
          setIsClosing(false);
          setIndex(null);
        }}
        onCancel={e => {
          e.preventDefault();
          closeDemo();
        }}
        onClick={e => {
          if (e.target === e.currentTarget) closeDemo();
        }}
      >
        <div className={d.header}>
          <div id="demo-title">Projeto <span>AS-2026-0001</span></div>
          <span>Prévia ilustrativa</span>
          <button type="button" aria-label="Fechar demonstração" onClick={closeDemo}>
            <X aria-hidden />
          </button>
        </div>
        {stage && index !== null && (
          <>
            <div ref={body} className={d.body}>
              <nav className={d.nav} aria-label="Etapas da demonstração"
                style={{ "--step": index } as CSSProperties}>
                <span className={d.indicator} aria-hidden />
                {stages.map(({ label, Icon }, i) => (
                  <button type="button" key={label} aria-current={i === index ? "step" : undefined}
                    onClick={() => goTo(i)}>
                    <Icon aria-hidden />{label}
                  </button>
                ))}
              </nav>
              <div className={d.content}>
                <span className={s.kicker}>Etapa {index + 1} de {stages.length}</span>
                <h2 aria-live="polite" aria-atomic="true">{stage.title}</h2>
                <p>{stage.text}</p>
                <div key={stage.label} data-dir={dir} className={`${s.visual} ${d.visual}`}>{stage.visual}</div>
              </div>
            </div>
            <div className={d.controls}>
              <button type="button" disabled={index === 0} className={`${s.action} ${s.secondary}`}
                onClick={() => {
                  if (index === 1) nextButton.current?.focus({ preventScroll: true });
                  goTo(index - 1);
                }}>
                <ArrowLeft aria-hidden /> Anterior
              </button>
              {index < stages.length - 1 ? (
                <button ref={nextButton} type="button" className={`${s.action} ${s.primary}`} onClick={() => goTo(index + 1)}>
                  Próxima etapa <ArrowRight aria-hidden />
                </button>
              ) : (
                <a href={hasSession ? landingConfig.dashboard : acesso.href} className={`${s.action} ${s.primary}`}
                  ref={node => {
                    if (node && document.activeElement === document.body) node.focus({ preventScroll: true });
                  }}>
                  {hasSession ? "Acessar painel" : acesso.label} <ArrowRight aria-hidden />
                </a>
              )}
            </div>
          </>
        )}
      </dialog>
    </>
  );
}

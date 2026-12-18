import { ArrowRight, Calculator, ChartNoAxesCombined, Check, FileArchive, FileCheck2, Files, FileText, FolderOpen, PanelsTopLeft, ScanLine, Waypoints, X, Zap } from "lucide-react";

import { Diagram } from "./Diagram";
import s from "./landing.module.css";

const comparison = [
  ["Digitar o consumo da fatura em várias planilhas.", "Ler a conta uma vez e reaproveitar os dados em todo o projeto."],
  ["Refazer cálculos e ajustar o carimbo a cada mudança de norma.", "Conferir os cálculos e editar o carimbo da distribuidora no CAD."],
  ["Montar a proposta e calcular o retorno em arquivos separados.", "Gerar um PDF com economia projetada e prazo de retorno."],
  ["Procurar a versão certa de cada documento antes do protocolo.", "Revisar o checklist e exportar o dossiê completo em .ZIP."],
  ["Buscar em conversas quem já assinou ou pagou.", "Ver o andamento de cada cliente no CRM, do contato à instalação."],
];

export function Comparison() {
  return (
    <section id="solucao" className={`${s.container} ${s.section}`}>
      <h2>Menos retrabalho, mais controle.</h2>
      <div className={s.comparison}>
        {["Sem a plataforma", "Com o AutoSolar IA"].map((heading, col) => {
          const Icon = col === 0 ? X : Check;
          return (
            <div key={heading}>
              <h3>{heading}</h3>
              <ul>
                {comparison.map(row => <li key={row[col]}><Icon aria-hidden />{row[col]}</li>)}
              </ul>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function DataRows({ rows }: { rows: string[][] }) {
  return (
    <dl className={s.rows}>
      {rows.map(([label, value]) => (
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
      ))}
    </dl>
  );
}

function Invoice() {
  return (
    <div className={s.invoice}>
      <div className={s.bill}>
        <Zap aria-hidden /> Fatura
        <span />
        <svg aria-hidden viewBox="0 0 100 25" stroke="currentColor" strokeWidth="5">
          {[12, 16, 10, 19, 17, 21, 15, 17, 23, 19, 21, 22].map((h, i) => (
            <path key={i} d={`M${i * 8 + 4} 25v-${h}`} />
          ))}
        </svg>
      </div>
      <ArrowRight aria-hidden />
      <DataRows rows={[["Consumo", "1.250 kWh"], ["Tarifa", "R$ 0,92/kWh"], ["Classe", "B1"]]} />
    </div>
  );
}

function Projection() {
  return (
    <svg className={s.chart} role="img" aria-label="Exemplo de fluxo de caixa acumulado com retorno no quarto ano" viewBox="0 0 424 152">
      <g fill="none" stroke="var(--border)">
        <path d="M12 12h400M12 48h400M12 84h400M12 120h400M12 12v108M92 12v108M172 12v108M252 12v108M332 12v108M412 12v108" />
        <path d="M12 84H412" stroke="var(--ink-muted)" strokeDasharray="4 4" />
      </g>
      <path fill="var(--amber-500)" fillOpacity=".12" d="M12 116 92 101 172 84 252 64 332 40 412 12V84H12Z" />
      <path fill="none" stroke="var(--amber-500)" strokeWidth="3" d="M12 116 92 101 172 84 252 64 332 40 412 12" />
      {[116, 101, 84, 64, 40, 12].map((y, i) => (
        <g key={y}>
          <circle cx={12 + 80 * i} cy={y} r="4" fill="var(--surface)" stroke="var(--amber-600)" strokeWidth="2" />
          <text x={12 + 80 * i} y="142" fontSize="12" textAnchor="middle" fill="var(--ink-muted)">{i * 2}</text>
        </g>
      ))}
      <path d="M172 75V39" stroke="var(--ink-muted)" strokeDasharray="3 3" />
      <text x="12" y="34" fontSize="14" fontWeight="600" fill="var(--ink)">Payback em 4 anos</text>
    </svg>
  );
}

function Dossier() {
  return (
    <div className={s.dossier}>
      <div><FileArchive aria-hidden />.ZIP</div>
      <ul>
        {["Memorial_Descritivo.pdf", "Espelho_ART.pdf", "Unifilar.dxf"].map(file => (
          <li key={file}><FileText aria-hidden />{file}<FileCheck2 aria-hidden /></li>
        ))}
      </ul>
    </div>
  );
}

function Crm() {
  return (
    <div className={s.crm}>
      <ol>
        {["Contato", "Aceite", "Contrato", "Pagamento", "Instalação", "Concluído"].map(step => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      <div><FolderOpen aria-hidden /> Fichas técnicas <FolderOpen aria-hidden /> Normas</div>
    </div>
  );
}

const products = [
  {
    Icon: ScanLine,
    name: "Leitura de fatura com IA",
    description: "Extraia consumo, tarifa e classe de uma conta em PDF ou imagem. Confira os dados antes de calcular.",
    visual: <Invoice />,
  },
  {
    Icon: Calculator,
    name: "Dimensionamento elétrico",
    description: "Revise arranjo, corrente, cabos, disjuntor, DPS e queda de tensão com cálculos determinísticos em Python.",
    visual: <DataRows rows={[["Potência do arranjo", "10,54 kWp"], ["Corrente CA", "15,19 A"], ["Cabo CA", "10 mm²"], ["Queda de tensão", "0,54%"]]} />,
  },
  {
    Icon: ChartNoAxesCombined,
    name: "Proposta comercial em PDF",
    description: "Apresente o investimento, a economia projetada e o payback ao cliente, considerando a transição tarifária da Lei 14.300.",
    visual: <Projection />,
  },
  {
    Icon: Waypoints,
    name: "Diagrama unifilar AutoCAD .DXF",
    description: "Abra a prancha editável no CAD. As camadas, a simbologia e o carimbo seguem o modelo da concessionária selecionada.",
    visual: <div className={s.blueprint}><Diagram id="unifilar" /></div>,
  },
  {
    Icon: Files,
    name: "Memorial, ART e dossiê .ZIP",
    description: "Reúna o memorial descritivo, o espelho da ART e os anexos em um pacote para revisão e assinatura do responsável técnico.",
    visual: <Dossier />,
  },
  {
    Icon: PanelsTopLeft,
    name: "CRM e biblioteca técnica",
    description: "Acompanhe cada etapa do cliente e consulte as fichas técnicas dos equipamentos e as normas da distribuidora.",
    visual: <Crm />,
  },
];

export function Deliverables() {
  return (
    <section id="entregaveis" className={`${s.subtle} ${s.section}`}>
      <div className={s.container}>
        <h2>Do consumo ao projeto executivo.</h2>
        <p className={s.intro}>Confira os seis módulos da plataforma em um projeto ilustrativo.</p>
        <div className={s.products}>
          {products.map(({ Icon, name, description, visual }) => (
            <article key={name}>
              <h3><Icon aria-hidden />{name}</h3>
              <p>{description}</p>
              <div className={s.visual}>{visual}</div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Steps() {
  return (
    <section id="como-funciona" className={`${s.container} ${s.section}`}>
      <h2>Como funciona</h2>
      <ol className={s.steps}>
        {[
          ["Envie a fatura e os dados do projeto", "Confira o histórico de consumo, a unidade consumidora e a distribuidora."],
          ["Gere e revise os cálculos e a proposta", "Valide o dimensionamento elétrico e as premissas financeiras com a sua equipe."],
          ["Exporte o dossiê e acompanhe o cliente", "Após a revisão técnica, reúna os documentos para protocolo e atualize o CRM."],
        ].map(([title, text], i) => (
          <li key={title}><span>0{i + 1}</span><h3>{title}</h3><p>{text}</p></li>
        ))}
      </ol>
    </section>
  );
}

import { Calculator, ChartNoAxesCombined, Check, Files, FolderOpen, PanelsTopLeft, ScanLine, Waypoints, X } from "lucide-react";

import { DataRows, Dossier, Invoice, Projection } from "./Examples";
import { Diagram } from "./Diagram";
import s from "./landing.module.css";

const comparison = [
  ["Redigitar o consumo da fatura em várias planilhas.", "Reaproveitar os dados da fatura em todo o projeto."],
  ["Desenhar o unifilar do zero ou pagar pelo desenho a cada projeto.", "Revisar os cálculos e o .DXF já com o carimbo da distribuidora."],
  ["Montar a proposta e calcular o retorno em arquivos separados.", "Gerar um PDF com economia projetada e prazo de retorno."],
  ["Conferir a versão de cada arquivo antes do protocolo.", "Revisar a lista de documentos e exportar o dossiê em .ZIP."],
  ["Buscar em conversas quem já assinou ou pagou.", "Ver o andamento de cada cliente no CRM, do contato à instalação."],
];

export function Comparison() {
  return (
    <section id="solucao" className={`${s.container} ${s.section}`}>
      <h2>Menos retrabalho, mais controle sobre os custos.</h2>
      <p className={s.intro}>
        Ao gerar o unifilar automaticamente, sua integradora pode evitar o custo de contratar um projetista externo só para desenhar a prancha. A revisão e a assinatura do projeto continuam a cargo do responsável técnico.
      </p>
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

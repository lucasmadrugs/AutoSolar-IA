import { Check, FolderOpen, X } from "lucide-react";

import { DataRows, Dossier, Invoice, Projection } from "./Examples";
import { Diagram } from "./Diagram";
import { StartButton } from "./Hero";
import s from "./landing.module.css";

const comparison = [
  ["Redigitar o consumo da fatura em várias planilhas.", "Reaproveitar os dados da fatura em todo o projeto."],
  ["Desenhar o unifilar do zero ou pagar pelo desenho a cada projeto.", "Revisar os cálculos e o unifilar no modelo validado para a concessionária e a fase do projeto."],
  ["Montar a proposta e calcular o retorno em arquivos separados.", "Gerar um PDF com a economia estimada projetada e a previsão de retorno."],
  ["Conferir a versão de cada arquivo antes do protocolo.", "Revisar a lista de documentos e exportar o dossiê em .ZIP."],
  ["Buscar em conversas quem já assinou ou pagou.", "Ver o andamento de cada cliente no CRM, do contato à instalação."],
];

export function Comparison({ hasSession }: { hasSession: boolean }) {
  return (
    <section id="solucao" className={`${s.container} ${s.section}`}>
      <h2>O projetista externo sai da conta da prancha.</h2>
      <p className={s.intro}>
        O unifilar nasce dos dados do projeto, no modelo validado para a concessionária e a fase — onde ainda não há modelo validado, a plataforma declara a limitação em vez de improvisar. A revisão e a assinatura continuam com o responsável técnico.
      </p>
      <div className={s.comparison}>
        <h3>Hoje, na planilha e no CAD</h3>
        <h3>No AutoSolar IA</h3>
        <ol>
          {comparison.map(([today, here]) => (
            <li key={today}>
              <span><X aria-hidden />{today}</span>
              <span><Check aria-hidden />{here}</span>
            </li>
          ))}
        </ol>
      </div>
      <div className={s.sectionCta}>
        <StartButton hasSession={hasSession} />
        {!hasSession && <p>Solicite um convite para testar o primeiro projeto grátis somente em PDF com identidade travada.</p>}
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
    name: "Dados da fatura",
    description: "Registre e confira consumo, tarifa e classe da conta. No beta fechado, a conferência dos dados é manual, antes de qualquer cálculo.",
    visual: <Invoice />,
  },
  {
    name: "Dimensionamento elétrico",
    description: "Revise arranjo, corrente, cabos, disjuntor, DPS e queda de tensão com cálculos determinísticos em Python.",
    visual: <DataRows rows={[["Potência do arranjo", "10,54 kWp"], ["Corrente CA", "15,19 A"], ["Cabo CA", "10 mm²"], ["Queda de tensão", "0,54%"]]} />,
  },
  {
    name: "Proposta comercial em PDF",
    description: "Apresente o investimento, a economia estimada e o payback projetado ao cliente, com as premissas impressas e a transição tarifária da Lei 14.300. Estimativa não é promessa de retorno.",
    visual: <Projection />,
  },
  {
    name: "Diagrama unifilar AutoCAD .DXF",
    description: "Em projetos pagos ou com concessão, abra o DXF no AutoCAD ou LibreCAD para editar as camadas, a simbologia e o carimbo.",
    visual: <div className={`${s.blueprint} document-paper`} data-document-paper="true"><Diagram id="unifilar" /></div>,
  },
  {
    name: "Memorial, ART/TRT e dossiê .ZIP",
    description: "Reúna o memorial descritivo, a ART/TRT emitida pelo conselho e os anexos em um pacote para revisão e assinatura do responsável técnico.",
    visual: <Dossier />,
  },
  {
    name: "CRM e biblioteca técnica",
    description: "Acompanhe cada etapa do cliente e consulte as fichas técnicas dos equipamentos e as normas da distribuidora.",
    visual: <Crm />,
  },
];

export function Deliverables({ hasSession }: { hasSession: boolean }) {
  return (
    <section id="entregaveis" className={`${s.subtle} ${s.section}`}>
      <div className={s.container}>
        <h2>O dossiê, folha a folha.</h2>
        <p className={s.intro}>Este exemplo inclui arquivos editáveis. O que você pode exportar depende do acesso do projeto e do escopo validado para a concessionária.</p>
        <div className={s.products}>
          {products.map(({ name, description, visual }) => (
            <article key={name}>
              <h3>{name}</h3>
              <p>{description}</p>
              <div className={s.visual}>{visual}</div>
            </article>
          ))}
        </div>
        <div className={s.sectionCta}>
          <StartButton hasSession={hasSession} />
          <p>Da fatura ao dossiê no mesmo projeto.</p>
        </div>
      </div>
    </section>
  );
}

export function Steps() {
  return (
    <section id="como-funciona" className={`${s.container} ${s.section}`}>
      <h2>Você confere antes de assinar.</h2>
      <p className={s.intro}>Três momentos de revisão: os dados da fatura, os cálculos e o pacote que vai para protocolo.</p>
      <ol className={s.steps}>
        {[
          ["Confira a fatura", "Histórico de consumo, unidade consumidora e distribuidora."],
          ["Revise cálculo e proposta", "Dimensionamento elétrico e premissas financeiras, com a sua equipe."],
          ["Exporte o dossiê", "Documentos reunidos para o integrador revisar e protocolar, e cliente atualizado no CRM."],
        ].map(([title, text], i) => (
          <li key={title}><span>Passo {i + 1} de 3</span><h3>{title}</h3><p>{text}</p></li>
        ))}
      </ol>
    </section>
  );
}

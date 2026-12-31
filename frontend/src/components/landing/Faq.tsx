"use client";

import { useState } from "react";
import { Plus } from "lucide-react";

import s from "./landing.module.css";

function buildQuestions(totalConcessionarias: number) {
  return [
  [
    "A inteligência artificial inventa os cálculos elétricos?",
    "Não. No beta fechado, os dados da fatura são conferidos manualmente por você, sem leitura automática por IA externa. O motor em Python faz os cálculos de forma determinística. Com as mesmas entradas, os resultados se repetem. A memória de cálculo permite conferir corrente, cabos, proteções e queda de tensão.",
  ],
  [
    "Os diagramas .DXF abrem no AutoCAD e no LibreCAD?",
    "Sim. O DXF vetorial abre nos dois programas, com simbologia, cabos, proteções e carimbo em camadas separadas. O DXF, o Excel do memorial e os demais editáveis exigem projeto pago ou concessão. No primeiro projeto grátis, a exportação é somente em PDF com identidade travada. Os anexos E, F, G.1 e G.2 da CPFL ficam fora do pacote grátis.",
  ],
  [
    "O AutoSolar IA já contempla a minha concessionária?",
    `A busca por nome ou UF inclui ${totalConcessionarias} concessionárias e permissionárias mapeadas para consulta da norma — mapeada não significa dossiê validado. Hoje o recorte mais completo é o da Energisa, ainda em estudo e validação externa; Neoenergia e CPFL estão em estudo, e a Elektro tem recorte parcial, sem desenho validado para monofásico. Confira o escopo validado para a sua concessionária antes de protocolar. A distribuidora decide sobre a aprovação.`,
  ],
  [
    "A plataforma substitui a assinatura do responsável técnico (CREA/CFT)?",
    "Não. O AutoSolar não emite nem assina ART/TRT. Copie os dados do espelho, emita no CREA/CFT e anexe o PDF para conferência. A autenticidade deve ser verificada no conselho.",
  ],
  [
    "Os projetos e as faturas ficam protegidos contra o acesso de outras empresas?",
    "Sim. A API restringe o acesso à integradora da sessão. No PostgreSQL, as políticas de segurança por linha (RLS) reforçam esse isolamento. Os documentos de clientes ficam em armazenamento privado, com links de acesso temporários.",
  ],
  [
    "Preciso instalar algum software pesado ou configurar o AutoCAD?",
    "Não. O registro dos dados, os cálculos, a prévia do unifilar e a exportação dos arquivos funcionam no navegador. Você só precisa de um editor CAD se quiser modificar o .DXF após a exportação.",
  ],
  ];
}

export function Faq({ totalConcessionarias }: { totalConcessionarias: number }) {
  const questions = buildQuestions(totalConcessionarias);
  const [active, setActive] = useState<number | null>(null);
  return (
    <section id="faq" className={`${s.container} ${s.section} ${s.faq}`}>
      <div>
        <h2>Quem assina pergunta isto primeiro.</h2>
        <p>Cálculo, .DXF, concessionária e responsabilidade técnica — sem letra miúda.</p>
      </div>
      <div>
        {questions.map(([question, answer], i) => (
          <div key={question} className={s.question}>
            <h3>
              <button
                type="button"
                aria-expanded={active === i}
                aria-controls={`resposta-${i}`}
                onClick={() => setActive(active === i ? null : i)}
              >
                {question}<Plus aria-hidden />
              </button>
            </h3>
            <div id={`resposta-${i}`} className={s.answer} aria-hidden={active !== i} inert={active !== i}>
              <div>
                <p>{answer}</p>
                {i === 2 && <a href="#concessionarias">Buscar minha concessionária</a>}
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

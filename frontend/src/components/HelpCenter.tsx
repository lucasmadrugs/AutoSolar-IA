"use client";

import { useId, useState } from "react";
import { CircleHelp } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogBody, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const topics = [
  {
    title: "Jornada do projeto",
    questions: [
      [
        "Como chego ao dossiê?",
        "Em Novo Projeto, confira os dados do cliente e da fatura, escolha os equipamentos e gere o projeto. Confirme a concessionária, complete os documentos e confira os diagramas. Passe pela Revisão final antes de exportar o dossiê.",
      ],
      [
        "Quando a concessionária está pronta para o meu projeto?",
        "Confira em Normas e modelos se a ligação e a potência estão no escopo validado. Um módulo em estudo ou um projeto fora do escopo serve para conferência. Mesmo que a exportação esteja disponível, só avance para o protocolo quando a Revisão final indicar “Apto para protocolo”.",
      ],
    ],
  },
  {
    title: "Exportação",
    questions: [
      [
        "O que inclui o primeiro projeto grátis?",
        "A exportação é somente em PDF, com identidade visual fixa. Os anexos E, F, G.1 e G.2 da CPFL ficam fora do pacote grátis.",
      ],
      [
        "Como libero os arquivos editáveis?",
        "O DXF, o memorial em Excel e os demais editáveis exigem um projeto pago ou uma concessão que inclua esse direito.",
      ],
    ],
  },
  {
    title: "Revisão final e protocolo",
    questions: [
      [
        "Como resolvo uma pendência na Revisão final?",
        "Leia “O que corrigir” e use “Corrigir”, quando disponível, para abrir a etapa indicada. Ajuste os dados ou o documento e volte à Revisão final. Se faltar um modelo ou o projeto estiver fora do escopo, mantenha o dossiê como estudo.",
      ],
      [
        "Quem emite a ART/TRT oficial?",
        "O responsável técnico da integradora emite e assina a ART/TRT no conselho competente (CREA ou CFT). Use o espelho do sistema para preencher os dados e anexe o PDF oficial para conferência. O espelho não substitui o registro.",
      ],
      [
        "Quem protocola e quem decide a aprovação?",
        "O integrador confere as exigências vigentes e protocola o pedido junto à concessionária. A concessionária analisa o pedido e decide. O status “Apto para protocolo” não garante aprovação.",
      ],
    ],
  },
];

export function HelpCenter() {
  const [open, setOpen] = useState(false);
  const titleId = useId();

  return (
    <>
      <Button type="button" variant="ghost" aria-haspopup="dialog" onClick={() => setOpen(true)}>
        <CircleHelp aria-hidden="true" />
        Ajuda
      </Button>
      <Dialog open={open} onOpenChange={setOpen} labelledBy={titleId}>
        <DialogHeader onClose={() => setOpen(false)}>
          <DialogTitle id={titleId}>Central de ajuda</DialogTitle>
        </DialogHeader>
        <DialogBody className="space-y-5 text-sm text-[var(--ink)]">
          {topics.map(({ title, questions }) => (
            <section key={title}>
              <h3 className="mb-1 font-bold">{title}</h3>
              {questions.map(([question, answer]) => (
                <details key={question} className="border-b border-[var(--border)]">
                  <summary className="app-focus min-h-11 cursor-pointer rounded-[var(--radius-stamp)] py-3 font-medium hover:bg-[var(--surface-subtle)]">
                    {question}
                  </summary>
                  <p className="pb-4 leading-relaxed">{answer}</p>
                </details>
              ))}
            </section>
          ))}
          <p className="text-[var(--ink-muted)]">Canal de suporte pendente de definição.</p>
        </DialogBody>
      </Dialog>
    </>
  );
}

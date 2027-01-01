"use client";

import { useId, useState } from "react";
import { CircleHelp } from "lucide-react";

import { Textarea } from "@/components/ui/textarea";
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

type HelpContext = {
  screen: "Dashboard" | "Novo Projeto" | "Jornada do projeto";
  step?: number | null;
};

function ProblemReport({ screen, step }: HelpContext) {
  const [started, setStarted] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState("");
  const hint = useId();
  const context = [
    `Tela: ${screen}`,
    ...(step != null && Number.isSafeInteger(step) && step > 0 ? [`Etapa: ${step}`] : []),
    `Preparado em: ${started}`,
  ].join("\n");
  const report = `${context}\n\n${description.trim()}`;

  async function copyReport() {
    try {
      await navigator.clipboard.writeText(report);
      setStatus("Relato copiado. Nenhum dado foi enviado.");
    } catch {
      setStatus("Não foi possível copiar. Selecione o texto da prévia e copie manualmente.");
    }
  }

  return (
    <section className="space-y-3 rounded-[var(--radius-control)] border border-[var(--border)] p-4">
      <Button
        type="button"
        variant="outline"
        aria-expanded={Boolean(started)}
        onClick={() => {
          setStarted(started ? "" : new Date().toISOString());
          setStatus("");
        }}
      >
        Reportar problema
      </Button>
      <p className="text-[var(--ink-muted)]">
        Canal de suporte pendente de definição. Você pode copiar o relato para guardar. Nada é enviado.
      </p>
      {started && (
        <>
          <label className="block font-semibold" htmlFor={hint + "-description"}>O que aconteceu?</label>
          <p id={hint}>
            Descreva o que fez e o resultado esperado. Omita nomes, CPF, contatos, endereços,
            senhas e dados do projeto. Ao fechar a ajuda, o rascunho será descartado.
          </p>
          <Textarea
            id={hint + "-description"}
            aria-describedby={hint}
            autoComplete="off"
            spellCheck={false}
            maxLength={1500}
            value={description}
            onChange={(event) => {
              setDescription(event.target.value);
              setStatus("");
            }}
          />
          <label className="block font-semibold">
            Prévia do relato
            <Textarea className="mt-2 min-h-36 font-normal" readOnly value={report} />
          </label>
          <Button type="button" disabled={!description.trim()} onClick={copyReport}>Copiar relato</Button>
          <p role="status">{status}</p>
        </>
      )}
    </section>
  );
}

export function HelpCenter(context: HelpContext) {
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
          <ProblemReport key={String(open)} {...context} />
          <section>
            <h3 className="mb-2 font-bold">Guia rápido do primeiro projeto</h3>
            <ol className="list-decimal space-y-2 pl-5 leading-relaxed">
              <li><strong>Perfil técnico.</strong> Complete os dados da empresa e do responsável técnico.</li>
              <li><strong>Novo Projeto.</strong> Confira a unidade consumidora e o histórico de consumo com a fatura em mãos.</li>
              <li><strong>Equipamentos.</strong> Confira modelos e quantidades antes de gerar o projeto.</li>
              <li><strong>Documentos e diagramas.</strong> Confirme a distribuidora, anexe os documentos solicitados e confira a prancha.</li>
              <li><strong>Revisão final.</strong> Resolva as pendências antes de exportar. Se o dossiê estiver em estudo, use-o apenas para conferência.</li>
            </ol>
          </section>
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
        </DialogBody>
      </Dialog>
    </>
  );
}

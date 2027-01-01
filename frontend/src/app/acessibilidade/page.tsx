import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Declaração de acessibilidade | AutoSolar IA",
  description: "Estado atual, limitações conhecidas e compromissos de acessibilidade da AutoSolar IA.",
};

export default function AcessibilidadePage() {
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-10 sm:px-6">
      <Link href="/" className="text-sm font-medium underline underline-offset-4">
        Voltar ao início
      </Link>
      <h1 className="mt-6 text-3xl font-bold tracking-tight">Declaração de acessibilidade</h1>
      <p className="mt-4 leading-relaxed">
        A AutoSolar IA está em beta fechado e busca tornar a jornada do integrador utilizável
        por teclado, leitor de tela e em telas pequenas, nos temas claro e escuro. Esta página
        descreve o estado atual com honestidade: ela não é uma certificação de conformidade.
      </p>

      <h2 className="mt-8 text-xl font-semibold">O que já foi verificado</h2>
      <ul className="mt-3 list-disc space-y-2 pl-6 leading-relaxed">
        <li>
          Auditoria automatizada com axe nas telas da jornada, nos temas claro e escuro, sem
          violações críticas ou sérias encontradas na última rodada registrada.
        </li>
        <li>Navegação por teclado com foco visível e retorno de foco ao fechar diálogos.</li>
        <li>Refluxo em largura de 320px sem rolagem horizontal nas telas verificadas.</li>
        <li>Alvos de toque e contraste conferidos nas telas da jornada.</li>
        <li>Documentos e diagramas em papel claro, legíveis nos dois temas.</li>
      </ul>

      <h2 className="mt-8 text-xl font-semibold">Limitações conhecidas</h2>
      <ul className="mt-3 list-disc space-y-2 pl-6 leading-relaxed">
        <li>
          A auditoria automatizada não substitui teste com pessoas que usam tecnologia
          assistiva no dia a dia; esse teste ainda não foi feito.
        </li>
        <li>
          Alguns controles do quadro de diagrama têm alvo menor que o ideal e estão no
          backlog de correção.
        </li>
        <li>
          PDFs gerados podem não ter estrutura de leitura completa para leitor de tela;
          a prévia na plataforma é a referência acessível do conteúdo.
        </li>
        <li>Nem todas as telas administrativas passaram pela mesma rodada de auditoria.</li>
      </ul>

      <h2 className="mt-8 text-xl font-semibold">Canal para relatar barreiras</h2>
      <p className="mt-3 leading-relaxed">
        Canal de suporte pendente de definição. Assim que o canal oficial for publicado,
        esta página será atualizada com o endereço para relatar barreiras de acessibilidade
        e pedir o conteúdo em outro formato.
      </p>

      <p className="mt-8 text-sm opacity-80">
        Última revisão desta declaração: janeiro de 2027.
      </p>
    </main>
  );
}

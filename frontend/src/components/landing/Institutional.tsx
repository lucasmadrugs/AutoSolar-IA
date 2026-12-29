import { FileCheck2, Layers, LockKeyhole } from "lucide-react";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { contato, ctaPrincipal, landingConfig, navegacao } from "./landingConfig";
import { distribuidoras } from "./distribuidoras";
import { UtilitySearch } from "./UtilitySearch";
import { StartButton } from "./Hero";
import s from "./landing.module.css";

export function Coverage({ hasSession }: { hasSession: boolean }) {
  return (
    <section id="concessionarias" className={`${s.dark} ${s.section}`}>
      <div className={s.container}>
        <div className={s.coverage}>
          <div>
            <h2><span>{distribuidoras.length}</span> concessionárias, com a norma e a revisão.</h2>
            <p>Busque a sua por nome ou UF e veja a referência técnica antes de protocolar. O catálogo mapeia as normas; a validação do dossiê avança distribuidora a distribuidora, começando por São Paulo. A análise e a aprovação continuam sendo da distribuidora.</p>
            <UtilitySearch />
            <div className={s.searchNext}>
              <StartButton hasSession={hasSession} />
              <p>Achou a sua? Comece o primeiro projeto grátis já com a norma dela.</p>
            </div>
          </div>
          <div className={s.governance}>
            <h3>Seus arquivos, só da sua integradora</h3>
            <p><LockKeyhole aria-hidden /><span>Armazenamento privado e isolamento dos dados por integradora, do CRM aos documentos do cliente.</span></p>
            <p><Layers aria-hidden />Documentos estruturados conforme a Lei 14.300/2022 e a REN ANEEL 1.000/2021.</p>
            <p><FileCheck2 aria-hidden />Quem revisa, emite e assina é o responsável técnico.</p>
          </div>
        </div>
      </div>
    </section>
  );
}

export function Closing({ hasSession }: { hasSession: boolean }) {
  return (
    <section id="acesso" className={s.dark}>
      <div className={`${s.container} ${s.section} ${s.closing}`}>
        <h2>{hasSession ? "Seus projetos estão no painel." : "Traga uma fatura. Saia com o dossiê para revisar."}</h2>
        <p className={s.lead}>
          {hasSession
            ? "Retome o dimensionamento, a proposta e o dossiê da sua equipe."
            : "Crie a conta e gere o primeiro projeto grátis em PDF (DXF, Excel do memorial e arquivos editáveis nos projetos pagos). Confira cada cálculo antes de assinar."}
        </p>
        <div className={s.actions}>
          <StartButton hasSession={hasSession} />
          {!hasSession && (
            <a className={`${s.action} ${s.secondary}`} href={landingConfig.login}>
              Entrar na plataforma
            </a>
          )}
        </div>
      </div>
    </section>
  );
}

export function Footer({ hasSession }: { hasSession: boolean }) {
  return (
    <footer className={`${s.dark} ${s.footerWrap}`}>
      <div className={`${s.container} ${s.footer}`}>
        <div>
          <a className={s.brand} href="#inicio" aria-label="AutoSolar IA, voltar ao início">
            <AutoSolarLogo variant="dark" />
          </a>
          <p>{landingConfig.descricao}</p>
          {landingConfig.cnpj && <p>CNPJ {landingConfig.cnpj}</p>}
          <div className={s.footerCta}>
            <StartButton hasSession={hasSession} />
          </div>
        </div>
        <nav aria-label="Plataforma">
          <strong>Plataforma</strong>
          {navegacao.slice(0, 3).map(([text, href]) => <a key={href} href={href}>{text}</a>)}
        </nav>
        <nav aria-label="Acesso">
          <strong>Acesso</strong>
          {hasSession ? (
            <a href={landingConfig.dashboard}>Acessar painel</a>
          ) : (
            <>
              <a href={landingConfig.login}>Entrar</a>
              <a href="#acesso">{ctaPrincipal}</a>
            </>
          )}
          <a href="#como-funciona">Como funciona</a>
        </nav>
        <nav aria-label="Institucional">
          <strong>Institucional</strong>
          <a href="#faq">Perguntas frequentes</a>
          {contato && <a href={contato}>Contato</a>}
          {landingConfig.termos && <a href={landingConfig.termos}>Termos de uso</a>}
          {landingConfig.privacidade && (
            <a href={landingConfig.privacidade}>Política de dados e privacidade</a>
          )}
        </nav>
        <p className={s.giant} aria-hidden>AutoSolar IA</p>
        <p className={s.copyright}>© {new Date().getFullYear()} AutoSolar IA. Todos os direitos reservados.</p>
      </div>
    </footer>
  );
}

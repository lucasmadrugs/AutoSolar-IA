import { FileCheck2, Layers, LockKeyhole } from "lucide-react";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { acesso, contato, ctaPrincipal, landingConfig, navegacao } from "./landingConfig";
import { distribuidoras } from "./distribuidoras";
import dynamic from "next/dynamic";

// Abaixo da dobra e com o catálogo de concessionárias: chunk separado,
// fora do JS inicial da hero. SSR mantido (HTML completo, Genie intacto).
const UtilitySearch = dynamic(() =>
  import("./UtilitySearch").then((m) => m.UtilitySearch),
);
import { StartButton } from "./Hero";
import s from "./landing.module.css";

export function Coverage({ hasSession }: { hasSession: boolean }) {
  return (
    <section id="concessionarias" className={`${s.dark} ${s.section}`}>
      <div className={s.container}>
        <div className={s.coverage}>
          <div>
            <h2><span>{distribuidoras.length}</span> concessionárias mapeadas.</h2>
            <p>Busque por nome ou UF para consultar a norma e a revisão. Mapeada não significa dossiê validado: o recorte mais completo é o da Energisa, ainda em estudo e validação externa; Neoenergia e CPFL estão em estudo, e a Elektro tem recorte parcial, sem desenho validado para monofásico. Cabe à distribuidora analisar o projeto e decidir sobre a aprovação.</p>
            <UtilitySearch />
            <div className={s.searchNext}>
              <StartButton hasSession={hasSession} />
              <p>Confira o escopo disponível para sua concessionária.</p>
            </div>
          </div>
          <div className={s.governance}>
            <h3>Seus arquivos, só da sua integradora</h3>
            <p><LockKeyhole aria-hidden /><span>Armazenamento privado e isolamento dos dados por integradora, do CRM aos documentos do cliente.</span></p>
            <p><Layers aria-hidden />Documentos estruturados com referência à Lei 14.300/2022 e à REN ANEEL 1.000/2021, no escopo validado de cada concessionária.</p>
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
        <h2>{hasSession ? "Seus projetos estão no painel." : "Solicite acesso para sua integradora."}</h2>
        <p className={s.lead}>
          {hasSession
            ? "Retome o dimensionamento, a proposta e o dossiê da sua equipe."
            : landingConfig.ofertaInicial}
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
            <AutoSolarLogo variant="dark" loading="lazy" />
          </a>
          <p>{landingConfig.descricao}</p>
          <p>{landingConfig.razaoSocial}</p>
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
              <a href={acesso.href}>{ctaPrincipal}</a>
            </>
          )}
          <a href="#como-funciona">Como funciona</a>
        </nav>
        <nav aria-label="Institucional">
          <strong>Institucional</strong>
          <a href="#faq">Perguntas frequentes</a>
          {contato && <a href={contato}>Contato</a>}
          {landingConfig.emailPrivacidade && (
            <a href={`mailto:${landingConfig.emailPrivacidade}`}>Contato de privacidade</a>
          )}
          {landingConfig.emailSuporte && (
            <a href={`mailto:${landingConfig.emailSuporte}`}>Suporte</a>
          )}
          <a href={landingConfig.termoBeta}>Termo de Beta</a>
          {landingConfig.termos && <a href={landingConfig.termos}>Termos de uso</a>}
          {landingConfig.privacidade && (
            <a href={landingConfig.privacidade}>Política de dados e privacidade</a>
          )}
          <a href="/acessibilidade">Acessibilidade</a>
        </nav>
        <p className={s.giant} aria-hidden>AutoSolar IA</p>
        <p className={s.copyright}>© {new Date().getFullYear()} AutoSolar IA. Todos os direitos reservados.</p>
      </div>
    </footer>
  );
}

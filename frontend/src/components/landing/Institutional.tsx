import { ArrowRight, ChevronDown, FileCheck2, HardHat, Laptop, Layers, LockKeyhole, SolarPanel, TrendingUp, UserRound } from "lucide-react";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { acesso, contato, landingConfig, navegacao } from "./landingConfig";
import { distribuidoras } from "./distribuidoras";
import { StartButton } from "./Hero";
import s from "./landing.module.css";

const groups = ["CPFL", "Cemig", "Copel", "Celesc", "Energisa", "Neoenergia", "Enel", "Light", "EDP", "Equatorial"];

export function Coverage() {
  return (
    <section id="concessionarias" className={`${s.dark} ${s.section}`}>
      <div className={s.container}>
        <div className={s.coverage}>
          <div>
            <h2><span>{distribuidoras.length}</span> concessionárias mapeadas</h2>
            <p>Consulte as normas e os modelos de cada distribuidora para conferir o projeto antes do protocolo.</p>
            <ul className={s.groups}>
              {groups.map(group => <li key={group}>{group}</li>)}
            </ul>
          </div>
          <div className={s.governance}>
            <h3>Segurança e governança técnica</h3>
            <p><LockKeyhole aria-hidden /><span>Os arquivos são privados. A arquitetura multi-tenant isola os dados de cada integradora com RLS por empresa e <code>tenant_id</code> no CRM.</span></p>
            <p><Layers aria-hidden />A estrutura dos documentos considera a Lei 14.300/2022 e a REN ANEEL 1.000/2021.</p>
            <p><FileCheck2 aria-hidden />A revisão, a emissão e a assinatura final cabem ao responsável técnico. A aprovação depende da distribuidora.</p>
          </div>
        </div>
        <details className={s.directory}>
          <summary>Ver lista de concessionárias <ChevronDown aria-hidden /></summary>
          <ul>{distribuidoras.map(name => <li key={name}>{name}</li>)}</ul>
        </details>
      </div>
    </section>
  );
}

const profiles = [
  {
    Icon: SolarPanel,
    name: "Donos de integradoras",
    text: "Entregue mais projetos com a mesma equipe. Reaproveite os dados da fatura para enviar a proposta e preparar o dossiê.",
  },
  {
    Icon: HardHat,
    name: "Engenheiros e responsáveis técnicos",
    text: "Confira o memorial e a memória de cálculo, edite o .DXF e revise as exigências da distribuidora antes de assinar.",
  },
  {
    Icon: TrendingUp,
    name: "Times comerciais",
    text: "Explique o payback com as premissas da proposta e acompanhe cada cliente no CRM, do primeiro contato à instalação.",
  },
];

export function Audience() {
  return (
    <section className={`${s.container} ${s.section}`}>
      <h2>Feito para quem decide</h2>
      <div className={s.audience}>
        {profiles.map(({ Icon, name, text }) => (
          <div key={name}>
            <Icon aria-hidden />
            <h3>{name}</h3>
            <p>{text}</p>
          </div>
        ))}
      </div>
      {landingConfig.depoimentos.map(({ texto, autor, empresa }) => (
        <figure key={autor} className={s.quote}>
          <blockquote>{texto}</blockquote>
          <figcaption>{autor} · {empresa}</figcaption>
        </figure>
      ))}
    </section>
  );
}

export function Access() {
  return (
    <section id="acesso" className={`${s.subtle} ${s.section}`}>
      <div className={s.container}>
        <h2>Comece com a AutoSolar IA</h2>
        <div className={s.access}>
          <div>
            <UserRound aria-hidden />
            <div><h3>Já tenho uma conta</h3><p>Retome os projetos da sua equipe.</p></div>
            <a className={`${s.action} ${s.secondary}`} href={landingConfig.login}>Entrar</a>
          </div>
          <div>
            <Laptop aria-hidden />
            <div>
              <h3>Quero conhecer a plataforma</h3>
              <p>{contato ? "Converse com a equipe AutoSolar IA." : "Cadastre sua integradora para começar."}</p>
            </div>
            <a className={`${s.action} ${s.primary}`} href={acesso.href}>
              {acesso.label}<ArrowRight aria-hidden />
            </a>
          </div>
          {landingConfig.planos.map(plan => (
            <div key={plan.nome}>
              <div><h3>{plan.nome}</h3><p>{plan.preco}</p></div>
              <a className={`${s.action} ${s.secondary}`} href={plan.href}>Conhecer plano</a>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Closing({ hasSession }: { hasSession: boolean }) {
  return (
    <section className={s.dark}>
      <div className={`${s.container} ${s.section} ${s.closing}`}>
        <h2>Transforme sua engenharia em vantagem comercial.</h2>
        <div className={s.actions}>
          <StartButton hasSession={hasSession} />
          <a className={`${s.action} ${s.secondary}`} href={landingConfig.login}>
            Entrar na plataforma
          </a>
        </div>
      </div>
    </section>
  );
}

export function Footer() {
  return (
    <footer className={s.dark}>
      <div className={`${s.container} ${s.footer}`}>
        <div>
          <a className={s.brand} href="#inicio" aria-label="AutoSolar IA, voltar ao início">
            <AutoSolarLogo variant="dark" />
          </a>
          <p>{landingConfig.descricao}</p>
          {landingConfig.cnpj && <p>CNPJ {landingConfig.cnpj}</p>}
        </div>
        <nav aria-label="Plataforma">
          <strong>Plataforma</strong>
          {navegacao.slice(0, 3).map(([text, href]) => <a key={href} href={href}>{text}</a>)}
        </nav>
        <nav aria-label="Acesso">
          <strong>Acesso</strong>
          <a href={landingConfig.login}>Entrar</a>
          <a href="#acesso">{landingConfig.cta}</a>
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
        <p className={s.copyright}>© {new Date().getFullYear()} AutoSolar IA. Todos os direitos reservados.</p>
      </div>
    </footer>
  );
}

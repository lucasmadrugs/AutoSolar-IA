"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, LogIn, Menu, X } from "lucide-react";

import { AutoSolarLogo } from "@/components/brand/AutoSolarLogo";
import { Button } from "@/components/ui/button";
import { acesso, landingConfig, navegacao } from "./landingConfig";
import s from "./landing.module.css";

export function LandingHeader({ hasSession }: { hasSession: boolean }) {
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const [current, setCurrent] = useState("");

  useEffect(() => {
    // Uma faixa estreita no início da área de leitura identifica a seção atual.
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const href = "#" + entry.target.id;
        if (entry.isIntersecting) setCurrent(href);
        else setCurrent(previous => previous === href ? "" : previous);
      }
    }, { rootMargin: "-25% 0px -74% 0px" });

    for (const [, href] of navegacao) {
      const section = document.querySelector(href);
      if (section) observer.observe(section);
    }
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!open) return;
    const desktop = window.matchMedia("(min-width: 1041px)");
    const close = () => setOpen(false);
    desktop.addEventListener("change", close);
    return () => desktop.removeEventListener("change", close);
  }, [open]);

  const accountLink = (
    <Button asChild variant="outline" className={`${s.action} ${hasSession ? s.primary : s.secondary}`}>
      <a href={hasSession ? landingConfig.dashboard : landingConfig.login}>
        <LogIn aria-hidden /> {hasSession ? "Acessar painel" : "Entrar"}
      </a>
    </Button>
  );
  const links = navegacao.map(([text, href]) => (
    <a key={href} href={href} aria-current={current === href ? "location" : undefined} onClick={() => setOpen(false)}>
      {text}
    </a>
  ));

  return (
    <header
      className={s.header}
      onKeyDown={(e) => {
        if (open && e.key === "Escape") {
          setOpen(false);
          toggle.current?.focus();
        }
      }}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}
    >
      <div className={`${s.container} ${s.bar}`}>
        <a href="#inicio" className={s.brand} aria-label="AutoSolar IA, início" onClick={() => setOpen(false)}>
          <AutoSolarLogo />
        </a>
        <nav className={s.desktopNav} aria-label="Navegação principal">{links}</nav>
        <div className={s.headerActions}>
          {accountLink}
          {!hasSession && (
            <Button asChild className={`${s.action} ${s.primary} ${s.headerCta}`}>
              <a href={acesso.href}>{landingConfig.cta} <ArrowRight aria-hidden /></a>
            </Button>
          )}
          <button
            type="button"
            ref={toggle}
            className={s.menuToggle}
            aria-label={open ? "Fechar menu" : "Abrir menu"}
            aria-controls="menu-principal"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            {open ? <X aria-hidden /> : <Menu aria-hidden />}
          </button>
        </div>
      </div>
      {open && (
        <button
          type="button"
          className={s.menuBackdrop}
          tabIndex={-1}
          aria-label="Dispensar menu"
          onClick={() => {
            setOpen(false);
            toggle.current?.focus({ preventScroll: true });
          }}
        />
      )}
      <nav id="menu-principal" className={s.mobileNav} aria-label="Menu de navegação" hidden={!open}>
        <div className={s.container}>
          {links}
          <div className={s.menuActions}>
            {accountLink}
            {!hasSession && (
              <a className={`${s.action} ${s.primary}`} href={acesso.href}>
                {landingConfig.cta} <ArrowRight aria-hidden />
              </a>
            )}
          </div>
        </div>
      </nav>
    </header>
  );
}

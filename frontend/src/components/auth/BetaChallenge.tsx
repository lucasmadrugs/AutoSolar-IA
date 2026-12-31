"use client";

import Script from "next/script";
import { useEffect, useRef, useState } from "react";

const scripts = {
  turnstile: "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit",
  hcaptcha: "https://js.hcaptcha.com/1/api.js?render=explicit",
};
type Provider = keyof typeof scripts;
type Challenge = {
  render(node: HTMLElement, config: Record<string, unknown>): string;
  remove(id: string): void;
};
type Config = { closed: boolean; provider: Provider | "none"; siteKey: string };
const base = process.env.NEXT_PUBLIC_API_URL || "";

export function useBetaChallenge() {
  const [token, setToken] = useState<string | null>(null);
  const [closed, setClosed] = useState(true);
  const [attempt, setAttempt] = useState(0);
  return {
    token,
    closed,
    reset: () => {
      setToken(null);
      setAttempt((n) => n + 1);
    },
    widget: <BetaChallenge key={attempt} onToken={setToken} onClosed={setClosed} />,
  };
}

function BetaChallenge({
  onToken,
  onClosed,
}: {
  onToken: (token: string | null) => void;
  onClosed: (value: boolean) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const widget = useRef<{ api: Challenge; id: string } | null>(null);
  const [config, setConfig] = useState<Config>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const abort = new AbortController();
    fetch(base + "/api/v1/auth/beta", { cache: "no-store", signal: abort.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error();
        const data: Config = await response.json();
        if (abort.signal.aborted) return;
        onClosed(data.closed);
        if (data.provider === "none") onToken("");
        else if (!Object.hasOwn(scripts, data.provider) || !data.siteKey) throw new Error();
        setConfig(data);
      })
      .catch(() => {
        if (!abort.signal.aborted) setFailed(true);
      });
    return () => {
      abort.abort();
      if (widget.current) widget.current.api.remove(widget.current.id);
      widget.current = null;
    };
  }, [onToken, onClosed]);

  if (failed)
    return (
      <p role="alert" className="text-sm text-[var(--danger-text)]">
        Verificação anti-bot indisponível. Recarregue a página ou avise a administração.
      </p>
    );
  if (!config)
    return (
      <p role="status" className="text-xs">
        Preparando a verificação de segurança…
      </p>
    );
  if (config.provider === "none") return null;
  const { provider, siteKey } = config;
  const fail = () => {
    onToken(null);
    setFailed(true);
  };
  return (
    <>
      <Script
        src={scripts[provider]}
        onError={fail}
        onReady={() => {
          const api = (window as Window & Partial<Record<Provider, Challenge>>)[provider];
          if (!host.current || widget.current) return;
          if (!api) return fail();
          try {
            const id = api.render(host.current, {
              sitekey: siteKey,
              size: host.current.clientWidth < 304 ? "compact" : "normal",
              callback: onToken,
              "expired-callback": () => onToken(null),
              "error-callback": fail,
            });
            widget.current = { api, id };
          } catch {
            fail();
          }
        }}
      />
      <div ref={host} className="flex min-w-0 justify-center" aria-label="Verificação anti-bot" />
    </>
  );
}

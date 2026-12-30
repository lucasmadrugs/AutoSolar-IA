import React from "react";

import { cn } from "@/lib/utils";

interface AutoSolarLogoProps {
  /** "dark" = letras brancas + O solar âmbar (para fundos escuros #11182B); "light" = letras navy #11182B + O solar âmbar (para fundos claros); "mark" = ícone quadrado */
  variant?: "dark" | "light" | "mark";
  className?: string;
}

const ASSET_MAP = {
  dark: "/brand/autosolar-logo-dark.png",
  light: "/brand/autosolar-logo-light.png",
  mark: "/brand/autosolar-mark.png",
} as const;

export function AutoSolarLogo({ variant = "light", className }: AutoSolarLogoProps) {
  if (variant === "light") {
    return (
      <>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={ASSET_MAP.light}
          alt="AUTOSOLAR IA"
          draggable={false}
          className={cn(
            "autosolar-logo-for-light h-7 w-auto object-contain select-none",
            className,
          )}
        />
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={ASSET_MAP.dark}
          alt="AUTOSOLAR IA"
          draggable={false}
          className={cn(
            "autosolar-logo-for-dark h-7 w-auto object-contain select-none",
            className,
          )}
        />
      </>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={ASSET_MAP[variant]}
      alt="AUTOSOLAR IA"
      draggable={false}
      className={cn(
        variant === "mark" ? "h-10 w-10 object-contain" : "h-7 w-auto object-contain select-none",
        className,
      )}
    />
  );
}

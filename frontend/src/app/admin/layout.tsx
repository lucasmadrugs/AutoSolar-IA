import type { Metadata } from "next";
import React from "react";

import { AdminGuard } from "@/components/admin/AdminGuard";

export const metadata: Metadata = {
  title: "Painel Admin — AutoSolar IA",
  description: "Área administrativa interna somente leitura para acompanhamento do beta fechado.",
  robots: { index: false, follow: false },
};

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AdminGuard>{children}</AdminGuard>;
}

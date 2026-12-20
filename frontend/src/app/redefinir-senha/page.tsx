import { PasswordRecovery } from "@/components/auth/PasswordRecovery";

export const metadata = {
  title: "Redefinir senha | AutoSolar IA",
  robots: { index: false },
  referrer: "no-referrer" as const,
};

export default function ResetPage() {
  return <PasswordRecovery reset />;
}

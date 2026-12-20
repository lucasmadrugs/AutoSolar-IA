import { PasswordRecovery } from "@/components/auth/PasswordRecovery";

export const metadata = { title: "Recuperar senha | AutoSolar IA" };

export default function ForgotPage() {
  return <PasswordRecovery reset={false} />;
}

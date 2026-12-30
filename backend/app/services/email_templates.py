"""Mensagens de serviço fechadas. Nenhum HTML ou destinatário vindo do pedido."""
from datetime import datetime, timezone
from html import escape
from urllib.parse import quote

COPY = {
    "invite": (
        "Convite para o beta fechado",
        "Você recebeu um convite individual para o beta fechado do AutoSolar IA.",
        "Abrir cadastro", "/cadastro#convite=",
    ),
    "recovery": (
        "Redefinição de senha",
        "Recebemos um pedido para redefinir a senha da sua conta no AutoSolar IA.",
        "Redefinir minha senha", "/redefinir-senha#token=",
    ),
    "created": (
        "Conta criada",
        "Sua conta no AutoSolar IA foi criada. Esta mensagem confirma o cadastro.",
        "", "",
    ),
    "deleted": (
        "Conta excluída",
        "Sua conta no AutoSolar IA foi encerrada e as sessões foram canceladas. "
        "Dados compartilhados e registros sujeitos a retenção podem permanecer.",
        "", "",
    ),
}


def render(kind: str, *, origin: str = "", token: str = "", expires_at: int = 0) -> dict[str, str]:
    title, notice, action, path = COPY[kind]
    lines = [notice]
    html = [f"<h1>{escape(title)}</h1>", f"<p>{escape(notice)}</p>"]
    if path:
        if not (origin and token and expires_at):
            raise ValueError("Faltam dados do link")
        link = origin + path + quote(token, safe="")
        deadline = datetime.fromtimestamp(expires_at, timezone.utc).strftime("%d/%m/%Y às %H:%M:%S UTC")
        expiry = f"Link de uso único, válido até {deadline}."
        ignore = "Se você não solicitou, ignore esta mensagem. Não compartilhe o link."
        lines.extend([link, expiry, ignore])
        html.extend([
            f'<p><a href="{escape(link, quote=True)}">{action}</a></p>',
            f"<p>{expiry}</p>", f"<p>{ignore}</p>",
        ])
    return {
        "subject": f"{title} | AutoSolar IA",
        "text": "\n".join(lines),
        "html": '<div lang="pt-BR" style="font:16px/1.5 Arial,sans-serif;color:#172338">' + "".join(html) + "</div>",
    }

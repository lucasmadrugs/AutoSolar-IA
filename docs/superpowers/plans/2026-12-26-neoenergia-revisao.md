# Plano de implementação da revisão Neoenergia

[Desenho](../specs/2026-12-26-neoenergia-revisao-design.md). Aplicar no PR 54 em draft com FastAPI, SQLAlchemy, React e armazenamento já existente. Não mudar os critérios de outros grupos. Cada etapa começa com um teste que reproduz a falha e termina com a verificação do recorte.

1. [x] Separar manifesto público e diagnóstico em `dossier_manifest.py` e `neo_gd/documents.py`. Injetar marcadores de acompanhamento antes de gerar o ZIP e PDF prontos. Inspecionar os membros, textos e chaves. Recusar caminhos e nomes hostis inclusive no legado.
2. [x] Registrar SHA-256 e tamanho dos anexos em `api/v1/guided_flow.py` e das fotos em `api/v1/homologation.py`. Separar índice e verificação em `neo_gd/evidence.py`. Medir zero leituras Neo em GET e confirmação, testar arquivo alterado em ambas as exportações.
3. [x] Validar versão depois da gravação e expurgar com auditoria no upload e na troca. Em `test_neoenergia_grupo.py` cobrir concorrência, falha de exclusão, isolamento, limite, quota e limpeza.
4. [x] Isolar a decisão da interface em helper testável. Comparar alterações locais, identificar quem conferiu, formatar e validar CPF/CNPJ, apresentar impedimentos e separar detalhes avançados. Usar eventos estáveis e linguagem de conferência humana também nas saídas e no CAD.
5. [ ] Rodar pytest em `backend/tests`, testes Node, lint, TypeScript e build. Verificar os dois estados da conferência autenticada com dados sintéticos. Conferir a execução de CI do último commit e atualizar o PR com limites de validação.

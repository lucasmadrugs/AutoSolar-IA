# Homologação local com dados fictícios

Use Linux ou WSL, Python 3.12 e o ambiente virtual `backend/.venv` com as dependências do backend e de testes instaladas. Trabalhe em uma cópia de teste sem `backend/.env`. Se o arquivo já existir, use outra cópia do repositório e preserve a configuração existente.

Na raiz do repositório, execute um comando.

```bash
env -i APP_ENV=test backend/.venv/bin/python -I backend/scripts/seed_homologacao.py
```

O comando cria uma empresa, um usuário da empresa e um par cliente/projeto para cada chave canônica de `CONCESSIONARIAS_CAD_RULES`. São 64 pares na base deste PR. Os dados identificam cenários fictícios, sem documentos pessoais ou contatos reais. Os projetos começam como estudos para revisar a jornada. Equipamentos, responsabilidade técnica e anexos de protocolo dependem de conferência própria.

## Abrir e repetir

O comando informa a pasta privada em `/tmp/autosolar-172-<uid>-demo`. A conta é `homologacao@example.org`. Consulte a senha gerada no arquivo local `senha.txt` em um editor privado. Proteja a pasta inteira, inclusive o arquivo `jwt`. Os arquivos são descartáveis e podem desaparecer ao reiniciar a máquina.

Para usar a API com essa base, acrescente `--servir` ao comando após a criação. Ela escuta em `http://127.0.0.1:8017`. Aponte o frontend de teste para esse endereço com `BACKEND_INTERNAL_URL`. Encerre com Ctrl+C.

- Repetir o comando de criação confere a cobertura em modo de leitura e preserva edições, senha e IDs.
- Para recriar do zero, acrescente `--nome rodada2` com um nome novo. Use o mesmo nome com `--servir`. Os novos IDs e credenciais são aleatórios. Uma base incompleta exige outro nome.
- Para descartar, pare a API e remova somente a pasta de teste indicada. Nunca envie a pasta ao Git.

## Isolamento e prova

O processo recusa ambiente diferente de `test`, variáveis de conexão e arquivo de configuração do backend antes de importar a aplicação. Não aceita URL nem caminho de banco por argumento. O script limpa o ambiente e configura SQLite local explícito, armazenamento local e e-mail desabilitado. Confere o destino efetivo antes de criar o esquema. A cota de teste é 200 projetos. O cadastro aberto e os aceites sintéticos ficam restritos à preparação local.

O seed cria a base em pasta temporária e só publica a pasta final depois de verificar o login, a listagem e os vínculos. O teste de regressão cria a base duas vezes do zero, compara as distribuidoras e potências, testa recusas e verifica o SHA-256 do SQLite antes e depois da repetição.

```bash
env -i PATH="$PATH" APP_ENV=test DATABASE_URL=sqlite:///:memory: PYTHONPATH=backend backend/.venv/bin/python -m pytest -q backend/tests/test_seed_homologacao.py
```

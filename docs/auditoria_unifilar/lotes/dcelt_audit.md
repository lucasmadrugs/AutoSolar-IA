# DCELT · 5C · 19/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_dcelt.pdf) · [Ficha](../../../specs/unifilar/dcelt.json) · [Auditoria DXF](../previews/dcelt/audit.json) · [Placa](../previews/dcelt/placa.pdf)

[PDF cadastrado](https://www.dcelt.com.br/assets/files/Normas-Tecnicas-de-Mini-e-Microgeracao-Distribuida-Versao-2.pdf) · DCELT · Mini e microgeração · edição 2.0 · outubro/2019. Cópia do Supabase, SHA-256 `83f4264920f3a6707a418b9cdf4b22be4684a6cac949f5850759d38cd1034877`. Páginas físicas contadas desde a capa. O endereço público retornou 403.

Anexos 06 e 07. O diagrama 1 cita Iguaçu Energia na rede. Aplicação a confirmar com a DCELT. **Confirmar versão, identificação da rede e exigência da caixa. Obter padrão BT/MT vigente.** A classificação `conforme_texto_norma` descreve a adaptação de estudo à edição indicada. A vigência e a aprovação técnica estão pendentes. A simulação mantém o carimbo AutoSolar e os projetos reais usam o Universal.

| Elemento | Documento | Modelo anterior | Status | Tratamento |
|---|---|---|---|---|
| Ligação | §§6.6–7, pp. 12–13 | Sem faixas por potência | OK | Casos até 5 kW monofásico e acima de 10 kW trifásico. Conferir equilíbrio. Bifásico fora do estudo. |
| Caixa | §11.2, p. 18 e anexos 05–06, pp. 25–26 | Sem DSV | Divergente | §11.2 admite ausência da caixa e remete ao anexo de vistoria. Estudo com caixa IP 53, DSV, ramal DJ/DPS e lacre pelo anexo 06. |
| Topologia | Anexo 07, diagrama 1, p. 29 | Rede sem identificação específica | Divergente | Rede à direita, medidor antes do geral. O impresso cita Iguaçu Energia. Conferir com a DCELT e não transferir a outro cadastro. |
| Sinalização | §7, p. 13 e anexo 06, pp. 26–28 | Genérica | Divergente | Placa 25 × 18 cm. Verificar fixação e posição entre medição e caixa. |
| Dados do local | §7, p. 13 | Dados de ensaio | Ausente | Completar planta, ART, localização de módulos, altura do inversor e identificação do medidor. |

## Simulações com a engine

| Projeto | Entrada simulada | Rede FN/FF | Inversor | Corrente | Provas |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | BT simulada | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/dcelt/individual-mono.dxf) · [PDF](../previews/dcelt/individual-mono.pdf) · [PNG](../previews/dcelt/individual-mono.png) |
| Trifásico · 11.7 kWp | BT simulada | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/dcelt/individual-tri.dxf) · [PDF](../previews/dcelt/individual-tri.pdf) · [PNG](../previews/dcelt/individual-tri.png) |

A3 horizontal, DXF AC1024, um inversor string e medição direta. Os dados de cliente, UC, RT e entrada são de ensaio ou sinalizados como ausentes. A conferência gráfica e o ezdxf.audit não substituem o levantamento de campo nem a validação do RT.

# Desafio 03 · O Mistério do Festival Ilha do Som — Ciência de Dados

Pipeline em Python (pandas) que trata as vendas da produtora, cruza com os relatos do público e preenche a aba **Resumo** no formato que a Automação lê para montar o e-mail ao Diretor do Festival.

> **Status:** análise concluída com os 49 relatos reais. Todos os 10 números de conferência da aba LEIA-ME batem (8 de vendas e cruzamento + 49 relatos e 39 de problema).

## Resultado: aba Resumo (linha 2)

| Campo | Valor |
|---|---|
| ponto_critico | Praça de Alimentação, 20h - 22h |
| principal_motivo | Estoque |
| qtd_relatos_ponto_critico | 10 |
| variacao_vendas | -18,5% |
| recomendacoes | ver abaixo |

**Recomendações** (todas no ponto crítico, uma por motivo):

1) Repor o estoque antes das 20h na Praça de Alimentação, reforçando os itens mais vendidos (estoque zerado em 8 de 8 meias-horas entre 20h e 22h; 4 relatos de estoque).
2) Ter maquininhas reserva e internet redundante na Praça de Alimentação entre 20h e 22h (58 transações recusadas nos 2 dias; perda estimada de R$ 6.747,22).
3) Manter os 6 caixas abertos na Praça de Alimentação entre 20h e 22h (abaixo do padrão em 4 de 8 meias-horas; 3 relatos de fila).

Arquivos finais em `outputs/final/` (`resumo.csv`, `cruzamento.csv`, `planilha_squad_preenchida.xlsx`, mapas e bônus).

### As 3 perguntas

1. **Em qual horário e setor houve mais reclamação?** Na Praça de Alimentação, entre 20h e 22h: 10 dos 39 relatos de problema (26%). No festival inteiro, a faixa 20h - 22h concentra 22 dos 39 relatos.
2. **Principal motivo em cada local:**

   | Local | Fila | Estoque | Pagamento | Principal |
   |---|---|---|---|---|
   | Bar Central | 5 | 4 | 3 | Fila |
   | Bar Lagoa | 3 | 1 | 3 | Fila e Pagamento (empate) |
   | Bar Palco Principal | 3 | 2 | 4 | Pagamento |
   | Praça de Alimentação | 3 | 5 | 3 | Estoque |

3. **Que problema mais fez o festival perder dinheiro?** A falta de estoque na Praça de Alimentação entre 20h e 22h, agravada por falhas de pagamento às 21h. É o quadro com mais reclamações e o único em que as vendas caíram na faixa em que os bares mais cresceram (+67% a +92%). A Praça representa 43% do faturamento do festival.
   - A tag que mais aparece no festival é **Fila** (14 relatos). Mas onde ela se concentra, no Bar Central entre 18h e 20h, as vendas ainda subiram 65%: a fila incomoda, mas custou pouco.
   - No ponto crítico, os motivos ficaram próximos: Estoque 4, Fila 3, Pagamento 3. As vendas confirmam os três: estoque zerado em todas as meias-horas a partir das 20h nos dois dias, 25 e 26 transações recusadas às 21h e, no dia 14, 4 caixas abertos em vez de 6.
   - Correlação entre relatos de problema e variação das vendas nos 12 quadros com faixa anterior: r = -0,35. É fraca e são poucos pontos; serve de indício, não de prova.

## Como rodar

```bash
pip install -r requirements.txt
```

```bash
python src/analise.py --relatos data/relatos_teste.csv --saida outputs/teste
```

Com os relatos reais (também aceita o CSV ou XLSX baixado da aba **Relatos** da planilha do squad):

```bash
python src/analise.py --relatos data/relatos_site.csv --saida outputs/final
```

```bash
python -m pytest -q tests
```

O terminal mostra a conferência, a tabela do Cruzamento, a trilha do roteiro do ponto crítico e a linha 2 do Resumo.

## O que sai em `outputs/<pasta>/`

| Arquivo | Para quê |
|---|---|
| `resumo.csv` | Linha 2 da aba **Resumo** (A1:E1 = nomes dos campos do contrato de saída) |
| `cruzamento.csv` | As 16 linhas da aba **Cruzamento** (colunas A a I da planilha modelo) |
| `planilha_squad_preenchida.xlsx` | Abas Vendas, Relatos, Cruzamento, Resumo e Conferencia, prontas para copiar para a planilha do squad |
| `mapas_calor.png` | Mapas lado a lado: vendas e relatos de problema; o ponto crítico aparece com contorno |
| `mapa_variacao.png` | Variação de cada faixa em relação à anterior do mesmo setor |
| `vendas_limpa.csv`, `relatos_preparados.csv` | Bases tratadas |
| `eventos_pagamento.csv` | Meias-horas com pico de recusas e a receita estimada que deixou de entrar |
| `bonus_*.png`, `bonus_autores.csv` | Média de estrelas, vendas da noite, correlação reclamações x variação e concentração de relatos por autor |
| `conferencia.csv` | Números da aba LEIA-ME, esperado x obtido |

## Etapas (as mesmas do tutorial)

1. **Vendas:** padroniza setor (`bar central`, `Bar Principal`, `Praca de Alimentacao`) e faixa (`20:00-22:00` vira `20h - 22h`), converte `R$ 1.239,64` em número, padroniza `Sim/SIM/NÃO` e remove as 6 linhas copiadas.
2. **Relatos:** lê `dd/mm/aaaa às hh:mm`, cria `hora` e `faixa_horaria` e marca como problema só Fila/Estoque/Pagamento nos 4 pontos de venda. Entrada, Saída, palcos e Área Kids não contam.
3. **Cruzamento:** resume as duas bases por setor + faixa e junta (left join na grade 4 x 4).
4. **Variação:** `venda_faixa_anterior` = faixa de cima do mesmo setor; `variacao = venda / anterior - 1`.
5. **Ponto crítico:** roteiro "Do mapa ao ponto crítico". Começa no quadro com mais relatos de problema; se as vendas caíram, é o ponto crítico; se subiram, passa para o próximo.

### Conferência (aba LEIA-ME)

| Item | Esperado | Obtido |
|---|---|---|
| Linhas antes da limpeza | 134 | 134 |
| Linhas depois de remover cópias | 128 | 128 |
| Setores / faixas | 4 / 4 | 4 / 4 |
| Soma do valor vendido | R$ 225.993,47 | R$ 225.993,47 |
| Soma de transações recusadas | 339 | 339 |
| Bar Central, 16h - 18h | R$ 5.665,44 | R$ 5.665,44 |
| Linhas do Cruzamento | 16 | 16 |
| Relatos no site | 49 | 49 |
| Relatos de problema (Fila, Estoque ou Pagamento) | 39 | 39 |

## Premissas que o squad precisa validar

Estas são decisões de regra de negócio que o enunciado não fecha. Estão no código e podem ser trocadas:

1. **Quadros de 16h - 18h** não têm faixa anterior. O roteiro só confirma o ponto crítico quando há queda, então esses quadros são pulados. Eles só voltam se nenhum quadro com reclamação tiver queda de vendas.
2. **Empate no número de relatos:** vem primeiro o quadro com a **maior queda de vendas**, onde a reclamação custou mais.
3. **Empate de tag no ponto crítico:** vence a tag com **pior média de estrelas** (experiência mais grave). A trilha do terminal avisa quando há empate.
4. **Relatos fora de 16h às 00h** ficam sem faixa e não entram no cruzamento. A fórmula `SES` do tutorial jogaria, por exemplo, 00h30 em "16h - 18h".
5. **Perda estimada nos picos de recusa** (≥ 9 transações recusadas na meia-hora) = média das meias-horas vizinhas menos o que foi vendido. Serve para dimensionar o problema, não é um número contábil.
6. **Recomendações:** as três atacam o ponto crítico, uma por motivo. O principal motivo vem primeiro; os outros dois seguem pela quantidade de relatos no ponto crítico e, no empate, pela pior média de estrelas. Cada uma traz ação, local, horário e o número que a justifica.

## O que a base de vendas mostra sozinha

- A **Praça de Alimentação** fatura 43% do festival e é o **único setor cujas vendas caem na faixa 20h - 22h** (-18,5% sobre 18h - 20h). No mesmo horário, os três bares crescem de 67% a 92%.
- Nos dois dias, a Praça registra **estoque zerado a partir das 20h** (8 de 8 meias-horas entre 20h e 22h) e um **pico de recusas às 21h** (26 e 25 transações recusadas). No dia 14 ela funcionou com 4 caixas em vez de 6 entre 20h30 e 21h30.
- O **Bar Central entre 18h e 20h** operou com 2 caixas (o padrão é 4) em 7 de 8 meias-horas, mas as vendas ainda subiram 65%. A fila incomoda, mas custou menos do que parece.
- Os 12 picos de recusa somam cerca de **R$ 13,4 mil** de receita estimada não realizada. Metade disso (R$ 6,7 mil) está na Praça às 21h.

## Dados

- `data/raw/vendas_festival_ilha_do_som.xlsx`: base original da produtora (sem alterações).
- `data/relatos_teste.csv`: 18 relatos **inventados** (marcados com `[TESTE]`) para validar o pipeline, como pede o passo 3.3.
- `data/relatos_site.csv`: os 49 relatos reais da página de relatos do festival, no formato do contrato de entrada.

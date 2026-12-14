Português | [English](README.en.md)

# Retenção de clientes numa loja online de presentes

De cada 100 clientes novos, 40,5 voltam a comprar em até 90 dias. Os clientes que voltam em algum momento são 71,5% do total e fazem 96,2% da receita: em média, quem voltou deixou £ 3.805 no período, e quem comprou uma vez só, £ 382.

Painel interativo: [carvalhoo3.github.io/retencao-clientes-varejo/painel.html](https://carvalhoo3.github.io/retencao-clientes-varejo/painel.html)

![Tabela de calor da retenção mensal por coorte](graficos/coorte_retencao.png)

## O problema

Uma loja online do Reino Unido, sem loja física, vende presentes, e boa parte dos clientes são atacadistas. A dúvida de quem cuida dessa loja: depois da primeira compra, quantos clientes voltam, quanto vale fazer alguém voltar, e em quais clientes e produtos vale concentrar o esforço?

As vendas são as do conjunto [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), do UCI Machine Learning Repository (Chen, D., 2012, [doi:10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D)), publicado sob a licença [Creative Commons Atribuição 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), conforme a [página do conjunto na UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (conferida em 14/12/2026). Pode ser usado livremente, com crédito à fonte. São 1.067.371 linhas de 01/12/2009 a 09/12/2011, numa planilha com duas abas: fatura, código e descrição do produto, quantidade, data e hora, preço unitário, Customer ID e país. A planilha tem 45 MB e fica fora do Git; o `analise.py` baixa da UCI e o repositório guarda só os resultados agregados. Os valores estão em libras esterlinas (£), como na base, sem correção pela inflação.

## A abordagem

Comecei pela limpeza, em [`sql/00_limpeza.sql`](sql/00_limpeza.sql). Em vez de apagar linhas, a consulta dá a cada uma um motivo de saída, numa ordem fixa: duplicada, cancelamento (fatura com "C"), venda desfeita por um cancelamento igual, código de serviço (frete POST/DOT/C2, manual M, desconto D, amostras, ajuste de dívida, tarifas como BANK CHARGES e AMAZONFEE, vale-presente), quantidade ou preço menor ou igual a zero, e sem Customer ID. Assim dá para contar o que saiu e por quê ([`sql/01_limpeza_resumo.sql`](sql/01_limpeza_resumo.sql)). Casar cada cancelamento com a venda que ele desfaz é o que impede que pedidos enormes, depois cancelados, contem como receita. Das 1.067.371 linhas, ficaram 769.970 (72,1%): 5.835 clientes, 36.309 pedidos e £ 16,5 mi de receita.

Depois vieram as perguntas, cada uma num arquivo da pasta [`sql/`](sql/) que o `analise.py` roda no SQLite: visão geral por região (02), coorte mensal de retenção (03) e receita por coorte (04), recompra em 90 dias (05), quem voltou contra quem comprou uma vez (06), segmentos RFM (07), curva ABC dos produtos (08) e receita mensal de clientes novos e recorrentes (09).

A coorte é o centro da análise. A CTE `atividade` calcula quantos meses depois da primeira compra cada compra aconteceu, e a janela `MAX() OVER (PARTITION BY ...)` traz o tamanho da coorte (clientes no mês 0) para cada linha sem outro `JOIN`. Trecho de [`sql/03_coorte_mensal.sql`](sql/03_coorte_mensal.sql):

```sql
WITH atividade AS (
    SELECT
        c.regiao,
        c.coorte,
        (CAST(strftime('%Y', p.dia) AS INTEGER) - CAST(substr(c.coorte, 1, 4) AS INTEGER)) * 12
          + CAST(strftime('%m', p.dia) AS INTEGER) - CAST(substr(c.coorte, 6, 2) AS INTEGER)
                                         AS meses_depois,
        p.cliente,
        p.receita
    FROM compras p JOIN clientes c USING (cliente)
),
-- (a CTE "tudo" repete as linhas para o grupo Todos e para cada região)
celulas AS (
    SELECT grupo, coorte, meses_depois,
           COUNT(DISTINCT cliente) AS clientes,
           SUM(receita)            AS receita
    FROM tudo
    GROUP BY grupo, coorte, meses_depois
)
SELECT
    grupo, coorte, meses_depois, clientes,
    ROUND(100.0 * clientes / MAX(CASE WHEN meses_depois = 0 THEN clientes END)
        OVER (PARTITION BY grupo, coorte), 1)                AS pct_clientes
FROM celulas;
```

Para dividir os clientes, usei RFM. A nota de recência sai de `NTILE(5) OVER`, por quintil. A de frequência usa faixas fixas, porque muitos clientes empatam com 1 ou 2 compras. A parte de cada segmento no total vem de `SUM(...) OVER (PARTITION BY grupo)`. Trecho de [`sql/07_rfm_segmentos.sql`](sql/07_rfm_segmentos.sql):

```sql
WITH base AS (
    SELECT
        c.cliente, c.regiao,
        julianday(date((SELECT MAX(dia) FROM compras), '+1 day')) - julianday(MAX(p.dia)) AS recencia,
        COUNT(*)        AS frequencia,
        SUM(p.receita)  AS monetario
    FROM compras p JOIN clientes c USING (cliente)
    GROUP BY c.cliente, c.regiao
),
notas AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recencia DESC, cliente) AS r,
        CASE WHEN frequencia = 1 THEN 1 WHEN frequencia = 2 THEN 2
             WHEN frequencia <= 4 THEN 3 WHEN frequencia <= 9 THEN 4 ELSE 5 END AS f
    FROM base
)
-- (a CTE "segmentos" dá o nome do segmento pelas notas r e f)
SELECT
    grupo,
    segmento,
    COUNT(*)                                                                         AS clientes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY grupo), 1)             AS pct_clientes,
    ROUND(100.0 * SUM(monetario) / SUM(SUM(monetario)) OVER (PARTITION BY grupo), 1) AS pct_receita
FROM tudo
GROUP BY grupo, segmento;
```

A recompra em 90 dias ([`sql/05_recompra_90d.sql`](sql/05_recompra_90d.sql)) usa `ROW_NUMBER()` e `LEAD()` para achar, para cada cliente, o dia da compra seguinte à primeira.

Olhando a tabela de calor, as coortes de outubro a dezembro de 2010 pareciam mais fracas. Para saber se era ruído, fiz um teste de duas proporções em Python, com intervalo de confiança de 95%:

| Primeira compra | Clientes | Voltaram em 90 dias |
|---|---:|---:|
| out a dez/2010 | 773 | 32,5% |
| outros meses, jan/10 a ago/11 | 3.491 | 42,3% |

A diferença é de 9,8 pontos, com intervalo de 6,1 a 13,5 pontos e p-valor menor que 0,001. Mesmo no limite de baixo do intervalo, quem entrou no fim do ano volta 6 pontos a menos. Só que escolhi esse recorte depois de ver o gráfico, e ele cobre um ano: é uma pista para conferir em outro fim de ano. O mesmo teste entre Reino Unido (40,4%) e outros países (41,5%) dá p-valor 0,669, com intervalo de -4,0 a 6,2 pontos; daí não sai diferença nenhuma. Proporções, diferença, intervalo, z e p-valor ficam em `resultados/numeros.json`, na chave `testes`.

## O resultado

O bloco abaixo é escrito pelo `analise.py` a cada execução (a mesma lista está em `resultados/conclusoes.md`):

<!-- CONCLUSOES:INICIO -->
1. Base: de 1.067.371 linhas brutas, 769.970 (72,1%) são vendas de produto a cliente identificado. Sobram 5.835 clientes, 36.309 pedidos e £ 16,5 mi de receita de 01/12/2009 a 09/12/2011. O Reino Unido tem 91,2% dos clientes e 83,6% da receita. 21,2% das linhas não têm Customer ID e ficaram fora.
2. Recompra: dos 4.264 clientes que fizeram a primeira compra de jan/10 a ago/11, 40,5% voltaram a comprar em até 90 dias (em média 40 dias depois), 31,4% voltaram só depois disso e 28,1% não voltaram até o fim da base. Nas coortes de 2010 e 2011, em média 20,2% compram de novo no mês seguinte ao da entrada.
3. Valor de reter: 71,5% dos clientes compraram em mais de um dia e eles somam 96,2% da receita. Em média, quem voltou deixou £ 3.805 no período e quem comprou uma vez só, £ 382 (cerca de 10 vezes menos). De jan a nov/11, 91,0% da receita de cada mês veio de clientes que já tinham comprado antes.
4. Temporada: quem fez a primeira compra de outubro a dezembro de 2010 voltou menos em 90 dias (32,5%, 773 clientes) do que quem entrou nos outros meses (42,3%, 3.491 clientes). A diferença de 9,8 pontos tem intervalo de confiança de 95% de 6,1 a 13,5 pontos e p-valor menor que 0,001 (teste de duas proporções). Escolhi o recorte de fim de ano depois de olhar o gráfico, e ele cobre um ano só: é uma pista a confirmar em outro ano. Entre Reino Unido (40,4%) e outros países (41,5%) a diferença não é clara: p-valor 0,669, com o intervalo passando pelo zero.
5. Clientes: no RFM, os Campeões são 23,1% dos clientes e 69,1% da receita. O grupo Em risco (639 clientes que compravam com frequência e estão sumidos há 354 dias em média) somou £ 1,3 mi (7,9% da receita). Os Perdidos são 29,0% dos clientes e só 4,7% da receita.
6. Produtos: 1.012 de 4.611 produtos (21,9%) fazem 80% da receita (classe A). Os 51,7% da classe C somam só 5%. O produto que mais vende, REGENCY CAKESTAND 3 TIER, tem 1,6% da receita sozinho.
<!-- CONCLUSOES:FIM -->

Se eu levasse isso para a loja, começaria por quatro testes, todos com um grupo de comparação que não recebe a ação:

1. Um contato perto do dia 30 depois da primeira compra (reposição, novidades da classe A), já que a volta acontece em média 40 dias depois.
2. Um contato extra no começo do ano para quem entrou de outubro a dezembro.
3. Uma tentativa de reativar os 639 clientes Em risco, começando pelos de maior receita, antes de gastar com cliente novo.
4. Cuidado com o estoque dos 1.012 produtos da classe A, que sustentam os Campeões (69,1% da receita).

## Onde a conta pode enganar

- 21,2% das linhas não têm Customer ID. Sem ele não dá para seguir o cliente, então essas vendas ficam fora, junto com frete, taxas e ajustes.
- Cada cancelamento desfaz uma venda igual do mesmo cliente (produto, preço e quantidade). Cancelamento parcial não casa com a venda original, e a receita pode ficar um pouco alta.
- As duas abas da planilha repetem o período de 1 a 9/12/2010, e há linhas idênticas dentro das abas. Saíram 34.335 linhas idênticas.
- Dez/09 é o primeiro mês da base e junta clientes que já compravam antes. A coorte aparece marcada na tabela de calor e fica fora da conta dos 90 dias.
- Dez/11 vai só até o dia 9, e as coortes mais novas tiveram menos meses para voltar. Na conta dos 90 dias entram só clientes com 90 dias inteiros de acompanhamento (primeira compra até ago/11).
- "Voltar" quer dizer comprar de novo em outro dia: duas faturas no mesmo dia contam como uma visita.
- A região é o país da primeira compra. O Reino Unido tem 91,2% dos clientes e 83,6% da receita, então o grupo dos outros países é pequeno e oscila mais.
- Poucos atacadistas compram muito e puxam as médias para cima. Por isso o texto mostra também a parte dos clientes e da receita, e não só a média.
- Quem volta gasta mais, mas isso não prova que trazer um cliente de volta faz o gasto dele subir na mesma medida. Daí os testes com grupo de comparação.

## Rodar de novo

Python 3.9 ou mais novo, com pandas, numpy, matplotlib e openpyxl. Na pasta do projeto:

```
python -m pip install pandas numpy matplotlib openpyxl
python -I analise.py
```

A primeira execução leva uns 7 minutos: o script baixa o zip da UCI para `dados/`, lê as duas abas, guarda uma cópia em CSV para as próximas leituras e monta o banco SQLite. No fim, refaz `graficos/`, `resultados/` e o `painel.html` a partir de `painel_modelo.html`. Se o `-I` der "No module named pandas", rode sem ele.

Feito com SQLite, Python (pandas, numpy, matplotlib) e HTML, CSS e JavaScript no painel.

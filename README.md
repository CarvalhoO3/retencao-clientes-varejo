Português | [English](README.en.md)

# Retenção de clientes num varejo online: quantos voltam e quanto isso vale

## Resultado em 30 segundos

**Pergunta:** quantos clientes voltam a comprar depois da primeira compra, quanto vale reter, e em quais clientes e produtos a empresa deve focar?

**Resposta:** de cada 100 clientes novos, **40,5 voltam a comprar em até 90 dias**, e os clientes que voltam em algum momento (71,5%) fazem 96,2% da receita.

**Painel:** [carvalhoo3.github.io/retencao-clientes-varejo/painel.html](https://carvalhoo3.github.io/retencao-clientes-varejo/painel.html)

![Tabela de calor da retenção mensal por coorte](graficos/coorte_retencao.png)

Em média, quem voltou deixou £ 3.805 no período, contra £ 382 de quem comprou uma vez só.

## O que eu faria com isso

1. **Cuidar dos primeiros 90 dias.** 40,5% dos clientes novos voltam nesse prazo, em média 40 dias depois da primeira compra. Um contato perto de 30 dias (reposição, novidades dos produtos da classe A) é um bom ponto para testar se a recompra sobe.
2. **Tratar o cliente de fim de ano à parte.** Quem entrou de outubro a dezembro de 2010 voltou menos em 90 dias (32,5% contra 42,3% nos outros meses). Vale testar um contato extra no começo do ano seguinte.
3. **Reativar o grupo Em risco antes de buscar cliente novo.** São 639 clientes que compravam com frequência, estão sem comprar há 354 dias em média e já somaram £ 1,3 mi. Começar pelos de maior receita e medir com um grupo de comparação que não recebe o contato.
4. **Proteger os Campeões e o estoque da classe A.** Os Campeões são 23,1% dos clientes e 69,1% da receita; 1.012 de 4.611 produtos fazem 80% da receita.

Valores em **libras esterlinas (£)**, como na base, sem correção pela inflação.

## Dados

- **Fonte:** [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), UCI Machine Learning Repository (Chen, D., 2012, [doi:10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D)). São todas as vendas de uma loja online do Reino Unido, sem loja física, que vende presentes; segundo a página, muitos clientes são atacadistas.
- **Licença:** [Creative Commons Atribuição 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), conforme a [página do conjunto na UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (conferida em 14/12/2026). Uso livre com crédito à fonte.
- **Período:** 01/12/2009 a 09/12/2011, 1.067.371 linhas numa planilha com duas abas.
- **Colunas:** fatura, código do produto, descrição, quantidade, data e hora, preço unitário, Customer ID e país.

A base bruta (45 MB) não vai para o repositório: o `analise.py` baixa da UCI. Ficam só os resultados agregados.

## O que foi feito

1. **Leitura:** o script baixa o zip da UCI, lê as duas abas da planilha, guarda uma cópia em CSV (bem mais rápida de ler) e grava tudo num banco SQLite.
2. **Limpeza em SQL** ([`sql/00_limpeza.sql`](sql/00_limpeza.sql)): cada linha recebe um motivo, na ordem: duplicada, cancelamento (fatura com "C"), venda desfeita por um cancelamento igual, código de serviço (frete POST/DOT/C2, manual M, desconto D, amostras, ajuste de dívida, tarifas como BANK CHARGES e AMAZONFEE, vale-presente), quantidade ou preço menor ou igual a zero, e sem Customer ID. Das 1.067.371 linhas, ficaram 769.970 (72,1%): 5.835 clientes, 36.309 pedidos e £ 16,5 mi de receita.
3. **9 consultas SQL comentadas** na pasta [`sql/`](sql/), com CTEs e funções de janela (`ROW_NUMBER`, `LEAD`, `NTILE`, `SUM() OVER`, `MAX() OVER`):
   - `01_limpeza_resumo.sql`: quantas linhas saíram por motivo e o valor delas
   - `02_visao_geral.sql`: clientes, pedidos, produtos, receita e ticket médio, no total e por região
   - `03_coorte_mensal.sql`: coorte mensal de retenção (base da tabela de calor)
   - `04_receita_por_coorte.sql`: receita de cada coorte no mês de entrada e nos meses seguintes
   - `05_recompra_90d.sql`: quantos clientes novos voltam em até 90 dias
   - `06_valor_recompra.sql`: quem voltou x quem comprou uma vez só
   - `07_rfm_segmentos.sql`: segmentos RFM com clientes e receita de cada um
   - `08_curva_abc.sql`: curva ABC dos produtos
   - `09_mensal.sql`: receita de cada mês vinda de clientes novos e de recorrentes
4. **Estatística em Python:** teste de duas proporções (com intervalo de confiança de 95%) para comparar a recompra em 90 dias entre grupos.
5. **Gráficos** em [`graficos/`](graficos/) (matplotlib) e **painel interativo** de uma página, [`painel.html`](painel.html), montado pelo `analise.py` a partir de `painel_modelo.html`. No painel dá para filtrar por região do cliente (todos, Reino Unido, outros países), trocar a tabela de calor entre % de clientes e receita por cliente, ver a receita por mês ou por coorte, e buscar e ordenar os produtos. Sem JavaScript, aparecem as imagens e os números.
6. Os resultados de cada consulta ficam em CSV em `resultados/`, e os números do texto em `resultados/numeros.json`.

## SQL em destaque

Duas consultas que respondem às perguntas principais, tiradas dos arquivos em [`sql/`](sql/) que o `analise.py` executa no SQLite.

**Coorte de retenção** (trecho de [`sql/03_coorte_mensal.sql`](sql/03_coorte_mensal.sql)). A CTE `atividade` calcula quantos meses depois da primeira compra cada compra aconteceu; a função de janela `MAX() OVER (PARTITION BY ...)` pega o tamanho da coorte (clientes no mês 0) sem precisar de outro `JOIN`:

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

**Segmentos RFM** (trecho de [`sql/07_rfm_segmentos.sql`](sql/07_rfm_segmentos.sql)). `NTILE(5) OVER` dá a nota de recência por quintil, e `SUM(...) OVER (PARTITION BY grupo)` calcula a parte de cada segmento no total sem subconsulta:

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

A consulta de recompra em 90 dias ([`sql/05_recompra_90d.sql`](sql/05_recompra_90d.sql)) usa `ROW_NUMBER()` e `LEAD()` para achar, para cada cliente, o dia da compra seguinte à primeira.

## Análise estatística, em português simples

Pergunta: o cliente que chega no fim do ano volta menos? Comparei quem fez a primeira compra de outubro a dezembro de 2010 com quem entrou nos outros meses de jan/10 a ago/11.

- **Hipótese de partida (nula):** os dois grupos voltam na mesma proporção em 90 dias.
- **Resultado:** 32,5% (de 773 clientes) contra 42,3% (de 3.491). Diferença de 9,8 pontos.
- **Intervalo de confiança de 95%:** de 6,1 a 13,5 pontos. Ou seja, mesmo no cenário menos favorável, a diferença fica acima de 6 pontos.
- **p-valor:** menor que 0,001. Se não houvesse diferença de verdade, uma diferença deste tamanho apareceria por acaso em menos de 1 a cada 1.000 amostras.
- **Cuidado:** escolhi o recorte de fim de ano depois de olhar o gráfico por coorte, e é um ano só. Serve como pista para testar de novo, não como prova. O teste mostra diferença entre grupos, não a causa.

Os números do teste (proporções, diferença, intervalo, z e p-valor) ficam em `resultados/numeros.json`, na chave `testes`.

O mesmo teste entre Reino Unido (40,4%) e outros países (41,5%) dá p-valor 0,669, com o intervalo de -4,0 a 6,2 pontos passando pelo zero: não dá para dizer que um volta mais que o outro.

## Cuidados nas contas

- **Receita é de produto a cliente identificado.** 21,2% das linhas não têm Customer ID; elas ficam fora porque não dá para seguir o cliente. Frete, taxas e ajustes também saem.
- **Cancelamentos.** Cada cancelamento desfaz uma venda igual do mesmo cliente (produto, preço e quantidade). Cancelamentos parciais não casam com a venda original, então a receita pode ficar um pouco alta.
- **Linhas duplicadas.** As duas abas da planilha repetem 1 a 9/12/2010, e há linhas idênticas dentro das abas. Foram 34.335 linhas idênticas tiradas.
- **Coorte de dez/09.** É o primeiro mês da base, então junta clientes que já compravam antes. Ela aparece na tabela de calor marcada e fica fora da conta dos 90 dias.
- **Fim da base.** Dez/11 vai só até o dia 9, e as coortes mais novas tiveram menos meses para voltar. Na conta dos 90 dias só entram clientes que tiveram 90 dias inteiros (primeira compra até ago/11).
- **"Voltar"** é comprar de novo em outro dia. Duas faturas no mesmo dia contam como uma visita.
- **Região** é o país da primeira compra do cliente. O Reino Unido tem 91,2% dos clientes e 83,6% da receita, então o grupo "outros países" é pequeno e varia mais.
- **Atacadistas.** Poucos clientes compram muito e puxam as médias para cima; por isso o texto mostra também a parte dos clientes e da receita.
- **Associação, não causa.** Quem volta gasta mais, mas os dados não dizem que fazer o cliente voltar aumenta o gasto dele na mesma medida. As recomendações são para testar com grupo de comparação.

## Conclusões

Números gerados pelo `analise.py` (também em `resultados/conclusoes.md`):

<!-- CONCLUSOES:INICIO -->
1. Base: de 1.067.371 linhas brutas, 769.970 (72,1%) são vendas de produto a cliente identificado. Sobram 5.835 clientes, 36.309 pedidos e £ 16,5 mi de receita de 01/12/2009 a 09/12/2011. O Reino Unido tem 91,2% dos clientes e 83,6% da receita. 21,2% das linhas não têm Customer ID e ficaram fora.
2. Recompra: dos 4.264 clientes que fizeram a primeira compra de jan/10 a ago/11, 40,5% voltaram a comprar em até 90 dias (em média 40 dias depois), 31,4% voltaram só depois disso e 28,1% não voltaram até o fim da base. Nas coortes de 2010 e 2011, em média 20,2% compram de novo no mês seguinte ao da entrada.
3. Valor de reter: 71,5% dos clientes compraram em mais de um dia e eles somam 96,2% da receita. Em média, quem voltou deixou £ 3.805 no período e quem comprou uma vez só, £ 382 (cerca de 10 vezes menos). De jan a nov/11, 91,0% da receita de cada mês veio de clientes que já tinham comprado antes.
4. Temporada: quem fez a primeira compra de outubro a dezembro de 2010 voltou menos em 90 dias (32,5%, 773 clientes) do que quem entrou nos outros meses (42,3%, 3.491 clientes). A diferença de 9,8 pontos tem intervalo de confiança de 95% de 6,1 a 13,5 pontos e p-valor menor que 0,001 (teste de duas proporções). O recorte de fim de ano foi escolhido depois de olhar o gráfico, então vale como pista a confirmar em outro ano, não como prova. Entre Reino Unido (40,4%) e outros países (41,5%) a diferença não é clara: p-valor 0,669, com o intervalo passando pelo zero.
5. Clientes: no RFM, os Campeões são 23,1% dos clientes e 69,1% da receita. O grupo Em risco (639 clientes que compravam com frequência e estão sumidos há 354 dias em média) somou £ 1,3 mi (7,9% da receita). Os Perdidos são 29,0% dos clientes e só 4,7% da receita.
6. Produtos: 1.012 de 4.611 produtos (21,9%) fazem 80% da receita (classe A). Os 51,7% da classe C somam só 5%. O produto que mais vende, REGENCY CAKESTAND 3 TIER, tem 1,6% da receita sozinho.
<!-- CONCLUSOES:FIM -->

## Como rodar

Precisa de Python 3.9 ou mais novo, com pandas, numpy, matplotlib e openpyxl:

```
python -m pip install pandas numpy matplotlib openpyxl
```

Depois, dentro da pasta do projeto (leva uns 7 minutos na primeira vez, porque a planilha é grande):

```
python -I analise.py
```

O script baixa a base para `dados/` se ela não estiver lá (o mesmo que `curl.exe -L -o dados\online_retail_ii.zip "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"` no PowerShell) e gera `graficos/`, `resultados/` e `painel.html`. O `-I` faz o Python ignorar pacotes instalados só para o seu usuário; se aparecer "No module named pandas", instale num ambiente virtual ou rode sem o `-I`.

## Ferramentas

SQL (SQLite, com CTEs e funções de janela), Python (pandas, numpy, matplotlib), estatística (teste de duas proporções), HTML, CSS e JavaScript.

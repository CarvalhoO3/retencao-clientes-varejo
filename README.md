Português | [English](README.en.md)

# Retenção de clientes numa loja online de presentes

Uma loja online do Reino Unido quer saber se vale gastar para trazer de volta quem já comprou. Medi isso em dois anos de vendas reais: de cada 100 clientes novos, 40,5 voltam a comprar em até 90 dias (intervalo de confiança de 95%: 39,0% a 42,0%, com 4.264 clientes acompanhados). Quem volta em algum momento é 71,5% da clientela e responde por 96,2% da receita. Em média, quem voltou deixou £ 3.805 no período; quem comprou uma vez só, £ 382.

Painel interativo: [carvalhoo3.github.io/retencao-clientes-varejo/painel.html](https://carvalhoo3.github.io/retencao-clientes-varejo/painel.html)

![Tabela de calor da retenção mensal por coorte](graficos/coorte_retencao.png)

## O problema

A loja vende presentes só pela internet, e boa parte dos clientes são atacadistas. Quem cuida dela tem três dúvidas depois da primeira compra: quantos clientes voltam, quanto vale fazer alguém voltar, e em quais clientes e produtos concentrar o esforço.

Os dados são reais, de uma loja de verdade, e vêm do conjunto [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) do UCI Machine Learning Repository (Chen, D., 2012, [doi:10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D)). Baixo direto da UCI, sem passar por cópias do Kaggle. A licença é [Creative Commons Atribuição 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), conforme a [página do conjunto](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (conferida em 14/12/2026): uso livre com crédito à fonte. São 1.067.371 linhas de 01/12/2009 a 09/12/2011, em duas abas de planilha: fatura, código e descrição do produto, quantidade, data e hora, preço unitário, Customer ID e país. A planilha tem 45 MB e fica fora do Git; o `analise.py` baixa o arquivo e o repositório guarda só os agregados. Valores em libras esterlinas (£), como na base, sem correção pela inflação.

## A abordagem

Comecei pela limpeza, em [`sql/00_limpeza.sql`](sql/00_limpeza.sql). Em vez de apagar linhas, a consulta dá a cada uma um motivo de saída, numa ordem fixa: duplicada, cancelamento (fatura com "C"), venda desfeita por um cancelamento igual, código de serviço (frete POST/DOT/C2, manual M, desconto D, amostras, ajuste de dívida, tarifas como BANK CHARGES e AMAZONFEE, vale-presente), quantidade ou preço menor ou igual a zero, e sem Customer ID. Assim dá para contar o que saiu e por quê ([`sql/01_limpeza_resumo.sql`](sql/01_limpeza_resumo.sql)). Das 1.067.371 linhas, ficaram 769.970 (72,1%): 5.835 clientes, 36.309 pedidos e £ 16,5 mi de receita.

Cada pergunta virou um arquivo em [`sql/`](sql/), e o `analise.py` roda todos no SQLite: visão geral por região (02), coorte mensal de retenção (03) e receita por coorte (04), recompra em 90 dias (05), quem voltou contra quem comprou uma vez (06), segmentos RFM (07), curva ABC dos produtos (08) e receita mensal de clientes novos e recorrentes (09).

### A consulta da coorte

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

A recompra em 90 dias ([`sql/05_recompra_90d.sql`](sql/05_recompra_90d.sql)) usa `ROW_NUMBER()` e `LEAD()` para achar, para cada cliente, o dia da compra seguinte à primeira. No RFM ([`sql/07_rfm_segmentos.sql`](sql/07_rfm_segmentos.sql)), a nota de recência sai de `NTILE(5) OVER` e a parte de cada segmento no total vem de `SUM(SUM(monetario)) OVER (PARTITION BY grupo)`, sem subconsulta.

### O teste do fim de ano

Olhando a tabela de calor, as coortes de outubro a dezembro de 2010 pareciam mais fracas. Para ver se era ruído, fiz um teste de duas proporções em Python, com intervalo de confiança de 95%:

| Primeira compra | Clientes | Voltaram em 90 dias |
|---|---:|---:|
| out a dez/2010 | 773 | 32,5% |
| outros meses, jan/10 a ago/11 | 3.491 | 42,3% |

A diferença é de 9,8 pontos, com intervalo de 6,1 a 13,5 pontos e p-valor menor que 0,001. Mesmo no limite de baixo do intervalo, quem entrou no fim do ano volta 6 pontos a menos. Só que escolhi esse recorte depois de ver o gráfico, e ele cobre um ano: trato como pista a conferir em outro fim de ano. O mesmo teste entre Reino Unido (40,4%) e outros países (41,5%) dá p-valor 0,669, com intervalo de -4,0 a 6,2 pontos, e daí não tiro diferença nenhuma. O intervalo do número principal (39,0% a 42,0%) é de Wilson. Proporções, intervalos, z e p-valor ficam em `resultados/numeros.json`.

## O resultado

Esta lista sai do `analise.py` e é reescrita a cada execução:

<!-- CONCLUSOES:INICIO -->
1. Base: de 1.067.371 linhas brutas, 769.970 (72,1%) são vendas de produto a cliente identificado. Sobram 5.835 clientes, 36.309 pedidos e £ 16,5 mi de receita de 01/12/2009 a 09/12/2011. O Reino Unido tem 91,2% dos clientes e 83,6% da receita. 21,2% das linhas não têm Customer ID e ficaram fora.
2. Recompra: dos 4.264 clientes que fizeram a primeira compra de jan/10 a ago/11, 40,5% voltaram a comprar em até 90 dias (intervalo de confiança de 95% de 39,0% a 42,0%; em média 40 dias depois), 31,4% voltaram só depois disso e 28,1% não voltaram até o fim da base. Nas coortes de 2010 e 2011, em média 20,2% compram de novo no mês seguinte ao da entrada.
3. Valor de reter: 71,5% dos clientes compraram em mais de um dia e eles somam 96,2% da receita. Em média, quem voltou deixou £ 3.805 no período e quem comprou uma vez só, £ 382 (cerca de 10 vezes menos). De jan a nov/11, 91,0% da receita de cada mês veio de clientes que já tinham comprado antes.
4. Temporada: quem fez a primeira compra de outubro a dezembro de 2010 voltou menos em 90 dias (32,5%, 773 clientes) do que quem entrou nos outros meses (42,3%, 3.491 clientes). A diferença de 9,8 pontos tem intervalo de confiança de 95% de 6,1 a 13,5 pontos e p-valor menor que 0,001 (teste de duas proporções). Escolhi o recorte de fim de ano depois de olhar o gráfico, e ele cobre um ano só: é uma pista a confirmar em outro ano. Entre Reino Unido (40,4%) e outros países (41,5%) a diferença não é clara: p-valor 0,669, com o intervalo passando pelo zero.
5. Clientes: no RFM, os Campeões são 23,1% dos clientes e 69,1% da receita. O grupo Em risco (639 clientes que compravam com frequência e estão sumidos há 354 dias em média) somou £ 1,3 mi (7,9% da receita). Os Perdidos são 29,0% dos clientes e só 4,7% da receita.
6. Produtos: 1.012 de 4.611 produtos (21,9%) fazem 80% da receita (classe A). Os 51,7% da classe C somam só 5%. O produto que mais vende, REGENCY CAKESTAND 3 TIER, tem 1,6% da receita sozinho.
<!-- CONCLUSOES:FIM -->

Se eu levasse isso para a loja, proporia quatro testes, todos com um grupo de comparação que não recebe a ação:

1. Um contato perto do dia 30 depois da primeira compra (reposição, novidades da classe A), já que a volta acontece em média 40 dias depois.
2. Um contato extra no começo do ano para quem entrou de outubro a dezembro.
3. Uma tentativa de reativar os 639 clientes Em risco, começando pelos de maior receita, antes de gastar com cliente novo.
4. Cuidado com o estoque dos 1.012 produtos da classe A, que fazem 80% da receita.

## Escolhas que fiz no caminho

Marquei o motivo de saída de cada linha em vez de filtrar direto. Deu mais trabalho, mas é o que me deixa dizer que 21,2% das linhas saíram por falta de Customer ID e mostrar isso numa tabela.

Casei cada cancelamento com a venda que ele desfaz (mesmo cliente, produto, preço e quantidade). Sem isso, pedidos enormes que depois foram cancelados entrariam como receita.

Contei "voltar" por dia de compra, e não por fatura, para que uma segunda fatura no mesmo dia não conte como volta.

Na frequência do RFM, deixei o `NTILE(5)` de lado. 28,5% dos clientes compraram em um dia só, mais que um quinto da base, e com quintis clientes iguais cairiam em notas diferentes só pela ordem da consulta. Usei faixas fixas (1, 2, 3 a 4, 5 a 9, 10 ou mais dias).

Deixei de fora da conta dos 90 dias a coorte de dez/09, que mistura clientes antigos, e quem entrou depois de ago/11, que não teve 90 dias inteiros para voltar.

## Onde a conta pode enganar

- 21,2% das linhas não têm Customer ID. Sem ele não dá para seguir o cliente, então essas vendas ficam fora, junto com frete, taxas e ajustes.
- Cancelamento parcial não casa com a venda original, e a receita pode ficar um pouco alta.
- As duas abas da planilha repetem o período de 1 a 9/12/2010, e há linhas idênticas dentro das abas. Saíram 34.335 linhas idênticas.
- Dez/11 vai só até o dia 9, e as coortes mais novas tiveram menos meses para voltar. Por isso comparo coortes próximas entre si.
- A região é o país da primeira compra. O Reino Unido tem 91,2% dos clientes e 83,6% da receita, então o grupo dos outros países é pequeno e oscila mais.
- Poucos atacadistas compram muito e puxam as médias para cima. Por isso mostro também a parte dos clientes e da receita ao lado da média.
- Os intervalos tratam os clientes desta loja como amostra de um processo que continua. Eles medem o ruído da contagem; erro de registro na base fica fora deles.
- Quem volta gasta mais, mas isso não prova que trazer um cliente de volta faz o gasto dele subir na mesma medida. Daí os testes com grupo de comparação.

## O que eu faria a seguir

- Medir o tempo até a segunda compra com uma curva de sobrevivência (Kaplan-Meier), para aproveitar os clientes que entraram depois de ago/11 em vez de descartá-los.
- Conferir o efeito do fim de ano com outra temporada. Esta base acaba em 9/12/2011, então precisaria de dados mais novos da mesma loja.
- Separar atacadistas de clientes pequenos pelo tamanho do pedido e refazer a recompra para cada grupo.

## Rodar de novo

Python 3.9 ou mais novo, com pandas, numpy, matplotlib e openpyxl:

```
python -m pip install pandas numpy matplotlib openpyxl
python -I analise.py
```

A primeira execução leva uns 7 minutos: baixa o zip da UCI para `dados/`, guarda uma cópia em CSV e monta o banco SQLite. As seguintes levam cerca de 1 minuto. No fim, o script refaz `graficos/`, `resultados/`, a lista de resultados deste README e o `painel.html` a partir de `painel_modelo.html`.

Feito com SQLite, Python (pandas, numpy, matplotlib) e HTML, CSS e JavaScript no painel. Código sob licença [MIT](LICENSE); dados da UCI sob CC BY 4.0.

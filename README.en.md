[Português](README.md) | English

# Customer retention at an online gift shop

Out of every 100 new customers, 40.5 buy again within 90 days. Customers who come back at some point are 71.5% of the base and bring in 96.2% of revenue: on average a returning customer spent £3,805 over the period, a one-time buyer £382.

Interactive dashboard (in Portuguese): [carvalhoo3.github.io/retencao-clientes-varejo/painel.html](https://carvalhoo3.github.io/retencao-clientes-varejo/painel.html)

![Monthly retention heatmap by cohort](graficos/coorte_retencao.png)

## The problem

A UK online-only retailer sells gifts, many of them to wholesalers. The question a manager would ask: after the first order, how many customers return, what is a returning customer worth, and which customers and products deserve the effort?

The data is [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) from the UCI Machine Learning Repository (Chen, D., 2012, [doi:10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D)), released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as stated on the [UCI dataset page](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (checked on 14/12/2026). It holds 1,067,371 rows from 01/12/2009 to 09/12/2011. Values are in pounds sterling, not adjusted for inflation.

## The approach

Cleaning happens in SQL ([`sql/00_limpeza.sql`](sql/00_limpeza.sql)): each row gets one exit reason (duplicate, cancellation, sale undone by a matching cancellation, service code, zero or negative value, no Customer ID), so the losses can be counted. 769,970 rows remain: 5,835 customers, 36,309 orders and £16.5M in revenue.

Nine commented queries in [`sql/`](sql/), run by `analise.py` on SQLite, answer the questions: monthly cohorts, 90-day repeat rate, RFM segments, ABC curve and new vs returning revenue. The RFM query, for example, scores recency by quintile with a window function and gets each segment's share without a subquery:

```sql
WITH base AS (
    SELECT c.cliente, c.regiao,
           julianday(date((SELECT MAX(dia) FROM compras), '+1 day')) - julianday(MAX(p.dia)) AS recencia,
           COUNT(*) AS frequencia, SUM(p.receita) AS monetario
    FROM compras p JOIN clientes c USING (cliente)
    GROUP BY c.cliente, c.regiao
),
notas AS (
    SELECT *, NTILE(5) OVER (ORDER BY recencia DESC, cliente) AS r
    FROM base
)
-- ...
SELECT grupo, segmento, COUNT(*) AS clientes,
       ROUND(100.0 * SUM(monetario) / SUM(SUM(monetario)) OVER (PARTITION BY grupo), 1) AS pct_receita
FROM tudo
GROUP BY grupo, segmento;
```

The heatmap suggested that the October to December 2010 cohorts were weaker, so I ran a two-proportion z-test with a 95% confidence interval. Customers acquired in those months came back within 90 days less often: 32.5% (773 customers) vs 42.3% (3,491 customers) in other months, a 9.8-point gap with an interval of 6.1 to 13.5 points and a p-value below 0.001. I picked that split after looking at the chart, and it covers a single year, so it is a lead to check against another holiday season. UK vs other countries gives a p-value of 0.669: no clear difference.

## The result

Champions are 23.1% of customers and 69.1% of revenue. The "At risk" segment holds 639 customers who used to buy often, have been inactive for 354 days on average, and spent £1.3M in total. 1,012 of 4,611 products make 80% of revenue. With a control group each time, I would test a contact around day 30 after the first order (the return comes 40 days later on average), an extra contact early in the year for holiday-season customers, and a win-back attempt on the At risk group.

## Where the numbers can mislead

- 21.2% of rows have no Customer ID and are left out.
- Partial cancellations do not match the original sale, so revenue may be slightly high.
- The two sheets overlap on 1 to 9/12/2010; 34,335 identical rows were removed.
- December 2009 is the first month of the data and mixes in older customers, so it is left out of the 90-day count. Only customers with a full 90 days of follow-up (first order up to August 2011) enter it.
- A few wholesalers pull averages up, which is why shares of customers and revenue are shown too.

## Run it

Python 3.9+ with pandas, numpy, matplotlib and openpyxl:

```
python -m pip install pandas numpy matplotlib openpyxl
python -I analise.py
```

The first run downloads the data into `dados/` (about 7 minutes) and rebuilds `graficos/`, `resultados/` and `painel.html`. Every figure above comes from `resultados/numeros.json` and the CSV files in `resultados/`.

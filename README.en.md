[Português](README.md) | English

# Customer retention at an online gift shop

A UK online retailer wants to know whether it pays to bring back people who already bought. I measured it on two years of real sales: out of every 100 new customers, 40.5 buy again within 90 days (95% confidence interval: 39.0% to 42.0%, over 4,264 tracked customers). Customers who come back at some point are 71.5% of the base and bring in 96.2% of revenue. On average a returning customer spent £3,805 over the period; a one-time buyer, £382.

Interactive dashboard (in Portuguese): [carvalhoo3.github.io/retencao-clientes-varejo/painel.html](https://carvalhoo3.github.io/retencao-clientes-varejo/painel.html)

![Monthly retention heatmap by cohort](graficos/coorte_retencao.png)

## The problem

The shop sells gifts online only, and many customers are wholesalers. After the first order, the manager wants to know how many customers return, what a returning customer is worth, and which customers and products deserve the effort.

The data is real sales from a real shop: [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) from the UCI Machine Learning Repository (Chen, D., 2012, [doi:10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D)), downloaded straight from UCI rather than a Kaggle copy. It is released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as stated on the [dataset page](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (checked on 14/12/2026). It holds 1,067,371 rows from 01/12/2009 to 09/12/2011. The raw spreadsheet (45 MB) stays out of Git; only aggregates are versioned. Values are in pounds sterling, not adjusted for inflation.

## The approach

Cleaning happens in SQL ([`sql/00_limpeza.sql`](sql/00_limpeza.sql)): each row gets one exit reason (duplicate, cancellation, sale undone by a matching cancellation, service code, zero or negative value, no Customer ID), so the losses can be counted. 769,970 rows remain: 5,835 customers, 36,309 orders and £16.5M in revenue.

Nine commented queries in [`sql/`](sql/), run by `analise.py` on SQLite, answer the questions: monthly cohorts, 90-day repeat rate, RFM segments, ABC curve and new vs returning revenue. The cohort query computes months since first purchase in a CTE and brings the cohort size to every row with a window function instead of another join:

```sql
WITH atividade AS (
    SELECT c.regiao, c.coorte,
           (CAST(strftime('%Y', p.dia) AS INTEGER) - CAST(substr(c.coorte, 1, 4) AS INTEGER)) * 12
             + CAST(strftime('%m', p.dia) AS INTEGER) - CAST(substr(c.coorte, 6, 2) AS INTEGER) AS meses_depois,
           p.cliente, p.receita
    FROM compras p JOIN clientes c USING (cliente)
),
-- ...
celulas AS (
    SELECT grupo, coorte, meses_depois, COUNT(DISTINCT cliente) AS clientes
    FROM tudo
    GROUP BY grupo, coorte, meses_depois
)
SELECT grupo, coorte, meses_depois, clientes,
       ROUND(100.0 * clientes / MAX(CASE WHEN meses_depois = 0 THEN clientes END)
           OVER (PARTITION BY grupo, coorte), 1) AS pct_clientes
FROM celulas;
```

The 90-day repeat query uses `ROW_NUMBER()` and `LEAD()` to find each customer's next purchase day.

The heatmap suggested that the October to December 2010 cohorts were weaker, so I ran a two-proportion z-test with a 95% confidence interval. Customers acquired in those months came back within 90 days less often: 32.5% (773 customers) vs 42.3% (3,491 customers) in other months, a 9.8-point gap with an interval of 6.1 to 13.5 points and a p-value below 0.001. I picked that split after looking at the chart, and it covers a single year, so I treat it as a lead to check against another holiday season. UK vs other countries gives a p-value of 0.669: no clear difference. The interval on the headline rate is a Wilson interval.

## The result

Champions are 23.1% of customers and 69.1% of revenue. The "At risk" segment holds 639 customers who used to buy often, have been inactive for 354 days on average, and spent £1.3M in total. 1,012 of 4,611 products make 80% of revenue. With a control group each time, I would test a contact around day 30 after the first order (the return comes 40 days later on average), an extra contact early in the year for holiday-season customers, and a win-back attempt on the At risk group.

## Choices I made

I tagged every row with an exit reason instead of filtering it away, so I can show that 21.2% of rows left for lacking a Customer ID. I matched each cancellation to the sale it undoes, so large orders that were later cancelled do not count as revenue. A "return" is a purchase on a different day, so a second invoice on the same day is not a return. For RFM frequency I did not use quintiles: 28.5% of customers bought on a single day, more than a fifth of the base, so identical customers would get different scores depending on row order. I used fixed bands instead.

## Where the numbers can mislead

- 21.2% of rows have no Customer ID and are left out.
- Partial cancellations do not match the original sale, so revenue may be slightly high.
- The two sheets overlap on 1 to 9/12/2010; 34,335 identical rows were removed.
- December 2009 is the first month of the data and mixes in older customers, so it is left out of the 90-day count. Only customers with a full 90 days of follow-up (first order up to August 2011) enter it.
- A few wholesalers pull averages up, which is why shares of customers and revenue are shown next to the averages.
- Returning customers spend more, but that does not prove that winning a customer back raises their spending by the same amount.

## Next steps

I would model time to second purchase with a survival curve (Kaplan-Meier) to use the customers who joined after August 2011, check the holiday effect against another season with newer data from the same shop, and split wholesalers from small buyers by order size.

## Run it

Python 3.9+ with pandas, numpy, matplotlib and openpyxl:

```
python -m pip install pandas numpy matplotlib openpyxl
python -I analise.py
```

The first run downloads the data into `dados/` (about 7 minutes) and rebuilds `graficos/`, `resultados/` and `painel.html`. Code under the [MIT License](LICENSE); data from UCI under CC BY 4.0.

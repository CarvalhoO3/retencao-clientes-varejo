[Português](README.md) | English

# Customer retention in an online retailer: how many come back and what it is worth

## Result in 30 seconds

**Question:** how many customers buy again after their first purchase, how much is retention worth, and which customers and products should the business focus on?

**Answer:** out of every 100 new customers, **40.5 buy again within 90 days**, and the customers who come back at some point (71.5%) bring in 96.2% of revenue.

**Dashboard:** [carvalhoo3.github.io/retencao-clientes-varejo/painel.html](https://carvalhoo3.github.io/retencao-clientes-varejo/painel.html) (in Portuguese)

![Monthly retention heatmap by cohort](graficos/coorte_retencao.png)

On average, a returning customer spent £3,805 over the period, against £382 for a one-time buyer.

## What I would do with this

1. **Focus on the first 90 days.** 40.5% of new customers return in that window, on average 40 days after the first purchase. A contact around day 30 is a good point to test whether repeat purchases go up.
2. **Treat holiday-season customers separately.** Customers acquired from October to December 2010 came back less within 90 days (32.5% vs 42.3% in other months).
3. **Win back the "At risk" segment before buying new customers.** 639 customers who used to buy often, inactive for 354 days on average, who spent £1.3M in total. Measure it against a control group.
4. **Protect the Champions and the A-class stock.** Champions are 23.1% of customers and 69.1% of revenue; 1,012 of 4,611 products make 80% of revenue.

## Data

- **Source:** [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), UCI Machine Learning Repository (Chen, D., 2012, [doi:10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D)). All sales of a UK online gift retailer, 01/12/2009 to 09/12/2011, 1,067,371 rows.
- **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as stated on the [UCI dataset page](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (checked on 14/12/2026).
- After cleaning in SQL (duplicates, cancellations, service codes, zero or negative values, rows without Customer ID), 769,970 rows remain: 5,835 customers and £16.5M in revenue.

## What was done

- **SQL (SQLite):** a cleaning script and 9 commented queries in [`sql/`](sql/), run by `analise.py`, with CTEs and window functions (`ROW_NUMBER`, `LEAD`, `NTILE`, `SUM() OVER`, `MAX() OVER`): monthly retention cohorts, 90-day repeat rate, RFM segments, ABC curve and new vs returning revenue. See the "SQL em destaque" section of the Portuguese README.
- **Statistics (Python):** two-proportion z-test with a 95% confidence interval. Holiday-season customers vs the rest: a 9.8-point gap, interval 6.1 to 13.5 points, p-value below 0.001. The split was chosen after looking at the chart and covers one year only, so it is a lead to test again. UK vs other countries: p-value 0.669, no clear difference.
- **Charts** (matplotlib) in [`graficos/`](graficos/) and a one-page **dashboard** ([`painel.html`](painel.html)) generated from `painel_modelo.html`.
- All figures in the text come from `resultados/numeros.json` and the CSV files in `resultados/`.

## How to run

Python 3.9+ with pandas, numpy, matplotlib and openpyxl:

```
python -m pip install pandas numpy matplotlib openpyxl
python -I analise.py
```

The script downloads the data into `dados/` (about 7 minutes on the first run) and writes `graficos/`, `resultados/` and `painel.html`.

## Tools

SQL (SQLite, CTEs, window functions), Python (pandas, numpy, matplotlib), statistics (two-proportion test), HTML, CSS and JavaScript.

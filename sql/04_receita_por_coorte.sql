-- Pergunta: quanto cada coorte deixou de receita (£), e quanto disso veio
-- depois do mês da primeira compra (ou seja, de clientes que voltaram)?
-- receita_por_cliente = receita total da coorte / clientes novos da coorte.
-- Coortes mais novas tiveram menos meses para voltar: compare com cuidado.
WITH receita AS (
    SELECT
        c.regiao,
        c.coorte,
        p.cliente,
        p.receita,
        strftime('%Y-%m', p.dia) = c.coorte AS no_mes_da_coorte
    FROM compras p JOIN clientes c USING (cliente)
),
tudo AS (
    SELECT 'Todos' AS grupo, coorte, cliente, receita, no_mes_da_coorte FROM receita
    UNION ALL
    SELECT regiao, coorte, cliente, receita, no_mes_da_coorte FROM receita
)
SELECT
    grupo,
    coorte,
    COUNT(DISTINCT cliente)                                         AS clientes_novos,
    ROUND(SUM(receita), 2)                                          AS receita_total,
    ROUND(SUM(CASE WHEN no_mes_da_coorte THEN receita ELSE 0 END), 2)   AS receita_mes_entrada,
    ROUND(SUM(CASE WHEN no_mes_da_coorte THEN 0 ELSE receita END), 2)   AS receita_meses_seguintes,
    ROUND(100.0 * SUM(CASE WHEN no_mes_da_coorte THEN 0 ELSE receita END) / SUM(receita), 1)
                                                                    AS pct_receita_seguintes,
    ROUND(SUM(receita) / COUNT(DISTINCT cliente), 2)                AS receita_por_cliente
FROM tudo
GROUP BY grupo, coorte
ORDER BY grupo, coorte;

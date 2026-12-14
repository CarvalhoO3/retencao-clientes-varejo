-- Pergunta: quanto da receita de cada mês vem de clientes novos e quanto de
-- clientes que já tinham comprado antes (recorrentes)?
-- Cliente novo no mês = mês da compra igual ao mês da coorte dele.
-- Dez/2009 é o primeiro mês da base: todo cliente aparece como novo nele.
-- Dez/2011 vai só até o dia 9.
WITH mes AS (
    SELECT
        c.regiao,
        strftime('%Y-%m', p.dia)            AS mes,
        p.cliente,
        p.receita,
        strftime('%Y-%m', p.dia) = c.coorte AS novo
    FROM compras p JOIN clientes c USING (cliente)
),
tudo AS (
    SELECT 'Todos' AS grupo, mes, cliente, receita, novo FROM mes
    UNION ALL
    SELECT regiao, mes, cliente, receita, novo FROM mes
)
SELECT
    grupo,
    mes,
    COUNT(DISTINCT cliente)                                         AS clientes_ativos,
    COUNT(DISTINCT CASE WHEN novo THEN cliente END)                 AS clientes_novos,
    ROUND(SUM(receita), 2)                                          AS receita,
    ROUND(SUM(CASE WHEN novo THEN receita ELSE 0 END), 2)           AS receita_novos,
    ROUND(SUM(CASE WHEN novo THEN 0 ELSE receita END), 2)           AS receita_recorrentes,
    ROUND(100.0 * SUM(CASE WHEN novo THEN 0 ELSE receita END) / SUM(receita), 1) AS pct_recorrentes
FROM tudo
GROUP BY grupo, mes
ORDER BY grupo, mes;

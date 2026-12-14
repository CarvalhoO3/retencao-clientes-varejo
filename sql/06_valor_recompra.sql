-- Pergunta: quanto vale um cliente que volta, comparado a quem compra uma vez só?
-- Tipo de cliente pelo número de dias de compra no período inteiro:
-- "Comprou uma vez" (1 dia) e "Voltou" (2 dias ou mais).
-- Receita em libras (£).
WITH por_cliente AS (
    SELECT
        c.cliente, c.regiao,
        COUNT(*)            AS dias_de_compra,
        SUM(p.faturas)      AS pedidos,
        SUM(p.receita)      AS receita
    FROM compras p JOIN clientes c USING (cliente)
    GROUP BY c.cliente, c.regiao
),
tudo AS (
    SELECT 'Todos' AS grupo, * FROM por_cliente
    UNION ALL
    SELECT regiao, * FROM por_cliente
)
SELECT
    grupo,
    CASE WHEN dias_de_compra = 1 THEN 'Comprou uma vez' ELSE 'Voltou' END AS tipo,
    COUNT(*)                                                       AS clientes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY grupo), 1)       AS pct_clientes,
    ROUND(SUM(receita), 2)                                         AS receita,
    ROUND(100.0 * SUM(receita) / SUM(SUM(receita)) OVER (PARTITION BY grupo), 1) AS pct_receita,
    ROUND(AVG(receita), 2)                                         AS receita_media,
    ROUND(AVG(pedidos), 1)                                         AS pedidos_medios
FROM tudo
GROUP BY grupo, tipo
ORDER BY grupo, tipo;

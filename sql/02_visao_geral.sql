-- Pergunta: qual o tamanho do negócio no período, no total e por região?
-- Região do cliente = país da primeira compra (Reino Unido x outros países).
-- Receita em libras (£): soma de quantidade x preço das vendas mantidas.
WITH por_regiao AS (
    SELECT c.regiao AS grupo, v.*
    FROM vendas v JOIN clientes c USING (cliente)
),
tudo AS (
    SELECT 'Todos' AS grupo, v.* FROM vendas v
    UNION ALL
    SELECT * FROM por_regiao
)
SELECT
    grupo,
    MIN(date(data))                               AS primeira_data,
    MAX(date(data))                               AS ultima_data,
    COUNT(*)                                      AS linhas,
    COUNT(DISTINCT fatura)                        AS pedidos,
    COUNT(DISTINCT cliente)                       AS clientes,
    COUNT(DISTINCT codigo)                        AS produtos,
    COUNT(DISTINCT pais)                          AS paises,
    ROUND(SUM(receita), 2)                        AS receita,
    ROUND(SUM(receita) / COUNT(DISTINCT fatura), 2)  AS ticket_medio,
    ROUND(SUM(receita) / COUNT(DISTINCT cliente), 2) AS receita_por_cliente
FROM tudo
GROUP BY grupo
ORDER BY CASE grupo WHEN 'Todos' THEN 0 WHEN 'Reino Unido' THEN 1 ELSE 2 END;

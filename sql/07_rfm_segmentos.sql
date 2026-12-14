-- Pergunta: em quais clientes focar? Segmentação RFM simples.
-- R (recência) = dias desde a última compra até 10/12/2011 (dia seguinte ao
--   fim da base). Nota de 1 a 5 por quintil: 5 = comprou mais recentemente.
-- F (frequência) = dias de compra no período. Nota por faixa fixa:
--   1 compra = 1, 2 = 2, 3 a 4 = 3, 5 a 9 = 4, 10 ou mais = 5.
--   (Faixa fixa porque muitos clientes empatam com 1 ou 2 compras.)
-- M (monetário) = receita do cliente no período, em £ (mostrada, não usada
--   na regra dos segmentos).
-- Segmentos, testados nesta ordem:
--   Campeões             R >= 4 e F >= 4
--   Fiéis                R >= 3 e F >= 3
--   Novos ou promissores R >= 4 e F <= 2
--   Em risco             R <= 2 e F >= 3
--   Perdidos             R <= 2 e F <= 2
--   Precisam de atenção  o resto (R = 3 e F <= 2)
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
        -- função de janela: quintis de recência (mais recente = nota 5)
        NTILE(5) OVER (ORDER BY recencia DESC, cliente) AS r,
        CASE WHEN frequencia = 1 THEN 1 WHEN frequencia = 2 THEN 2
             WHEN frequencia <= 4 THEN 3 WHEN frequencia <= 9 THEN 4 ELSE 5 END AS f
    FROM base
),
segmentos AS (
    SELECT
        *,
        CASE
            WHEN r >= 4 AND f >= 4 THEN 'Campeões'
            WHEN r >= 3 AND f >= 3 THEN 'Fiéis'
            WHEN r >= 4 AND f <= 2 THEN 'Novos ou promissores'
            WHEN r <= 2 AND f >= 3 THEN 'Em risco'
            WHEN r <= 2 AND f <= 2 THEN 'Perdidos'
            ELSE 'Precisam de atenção'
        END AS segmento
    FROM notas
),
tudo AS (
    SELECT 'Todos' AS grupo, * FROM segmentos
    UNION ALL
    SELECT regiao, * FROM segmentos
)
SELECT
    grupo,
    segmento,
    COUNT(*)                                                               AS clientes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY grupo), 1)   AS pct_clientes,
    ROUND(SUM(monetario), 2)                                               AS receita,
    ROUND(100.0 * SUM(monetario) / SUM(SUM(monetario)) OVER (PARTITION BY grupo), 1) AS pct_receita,
    ROUND(AVG(monetario), 2)                                               AS receita_media,
    ROUND(AVG(recencia), 0)                                                AS recencia_media_dias,
    ROUND(AVG(frequencia), 1)                                              AS compras_medias
FROM tudo
GROUP BY grupo, segmento
ORDER BY grupo, receita DESC;

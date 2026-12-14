-- Pergunta: quantos produtos fazem 80% da receita? (curva ABC)
-- Ordena os produtos (código) da maior para a menor receita (£) e acumula.
-- Classe A = produtos que levam a receita acumulada até 80%;
-- B = de 80% a 95%; C = os 5% finais. Feito no total e por região do cliente.
-- Descrição = a mais comum do código nas vendas.
WITH descricao AS (
    SELECT codigo, descricao
    FROM (
        SELECT codigo, descricao,
               ROW_NUMBER() OVER (PARTITION BY codigo ORDER BY COUNT(*) DESC, descricao) AS ordem
        FROM vendas
        WHERE descricao IS NOT NULL
        GROUP BY codigo, descricao
    )
    WHERE ordem = 1
),
linhas AS (
    SELECT 'Todos' AS grupo, v.codigo, v.receita, v.quantidade, v.cliente FROM vendas v
    UNION ALL
    SELECT c.regiao, v.codigo, v.receita, v.quantidade, v.cliente
    FROM vendas v JOIN clientes c USING (cliente)
),
produto AS (
    SELECT grupo, codigo,
           SUM(receita)            AS receita,
           SUM(quantidade)         AS unidades,
           COUNT(DISTINCT cliente) AS clientes
    FROM linhas
    GROUP BY grupo, codigo
),
acumulado AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY grupo ORDER BY receita DESC, codigo) AS posicao,
        COUNT(*)     OVER (PARTITION BY grupo)                               AS total_produtos,
        100.0 * SUM(receita) OVER (PARTITION BY grupo ORDER BY receita DESC, codigo
                                   ROWS UNBOUNDED PRECEDING)
              / SUM(receita) OVER (PARTITION BY grupo)                       AS pct_acumulado
    FROM produto
)
SELECT
    a.grupo,
    a.posicao,
    a.codigo,
    d.descricao,
    ROUND(a.receita, 2)                                   AS receita,
    a.unidades,
    a.clientes,
    ROUND(100.0 * a.receita / SUM(a.receita) OVER (PARTITION BY a.grupo), 3) AS pct_receita,
    ROUND(a.pct_acumulado, 2)                             AS pct_acumulado,
    ROUND(100.0 * a.posicao / a.total_produtos, 2)        AS pct_produtos,
    -- a classe olha o acumulado ANTES do produto: o que cruza 80% ainda é A
    CASE WHEN a.pct_acumulado - 100.0 * a.receita / SUM(a.receita) OVER (PARTITION BY a.grupo) < 80 THEN 'A'
         WHEN a.pct_acumulado - 100.0 * a.receita / SUM(a.receita) OVER (PARTITION BY a.grupo) < 95 THEN 'B'
         ELSE 'C' END                                     AS classe
FROM acumulado a
LEFT JOIN descricao d USING (codigo)
ORDER BY a.grupo, a.posicao;

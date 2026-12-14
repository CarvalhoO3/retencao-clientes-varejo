-- Pergunta: de cada turma de clientes novos (coorte = mês da primeira
-- compra), quantos voltam a comprar 1, 2, 3... meses depois?
-- meses_depois = diferença em meses entre o mês da compra e o mês da coorte.
-- pct_clientes = clientes da coorte que compraram naquele mês / tamanho da coorte.
-- A coorte de dez/2009 junta clientes que já compravam antes do início da base.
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
tudo AS (
    SELECT 'Todos' AS grupo, coorte, meses_depois, cliente, receita FROM atividade
    UNION ALL
    SELECT regiao, coorte, meses_depois, cliente, receita FROM atividade
),
celulas AS (
    SELECT grupo, coorte, meses_depois,
           COUNT(DISTINCT cliente) AS clientes,
           SUM(receita)            AS receita
    FROM tudo
    GROUP BY grupo, coorte, meses_depois
)
SELECT
    grupo,
    coorte,
    meses_depois,
    clientes,
    -- função de janela: o tamanho da coorte é o número de clientes no mês 0
    MAX(CASE WHEN meses_depois = 0 THEN clientes END)
        OVER (PARTITION BY grupo, coorte)                    AS tamanho_coorte,
    ROUND(100.0 * clientes / MAX(CASE WHEN meses_depois = 0 THEN clientes END)
        OVER (PARTITION BY grupo, coorte), 1)                AS pct_clientes,
    ROUND(receita, 2)                                        AS receita
FROM celulas
ORDER BY grupo, coorte, meses_depois;

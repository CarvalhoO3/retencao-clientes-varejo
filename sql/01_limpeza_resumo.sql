-- Pergunta: quanto da base bruta sobra depois da limpeza, e por quê?
-- Conta linhas e valor (quantidade x preço) por motivo de exclusão.
-- O valor das linhas canceladas e com preço negativo sai negativo.
SELECT
    COALESCE(motivo, '7. Mantida (venda a cliente identificado)') AS motivo,
    COUNT(*)                                          AS linhas,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_linhas,
    ROUND(SUM(quantidade * preco), 2)                 AS valor_libras
FROM marcado
GROUP BY COALESCE(motivo, '7. Mantida (venda a cliente identificado)')
ORDER BY motivo;

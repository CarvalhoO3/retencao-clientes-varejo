-- Pergunta: quantos clientes novos voltam a comprar em até 90 dias?
-- "Voltar" = comprar de novo em outro dia (duas faturas no mesmo dia contam
-- como uma visita). Só entram clientes com 90 dias inteiros de
-- acompanhamento: primeira compra de jan/2010 a ago/2011 (a base vai até
-- 09/12/2011; quem entrou em 31/08/2011 tem até 29/11/2011). Dez/2009 fica
-- fora porque junta clientes que já compravam antes do início da base.
-- Também mostra quem voltou só depois dos 90 dias e quem nunca voltou até o
-- fim da base.
WITH proxima AS (
    SELECT
        cliente,
        dia,
        ROW_NUMBER() OVER (PARTITION BY cliente ORDER BY dia) AS ordem,
        -- função de janela: o dia da compra seguinte do mesmo cliente
        LEAD(dia) OVER (PARTITION BY cliente ORDER BY dia)    AS dia_seguinte
    FROM compras
),
primeira AS (
    SELECT
        c.cliente, c.regiao, c.coorte,
        julianday(p.dia_seguinte) - julianday(p.dia) AS dias_ate_voltar
    FROM proxima p JOIN clientes c USING (cliente)
    WHERE p.ordem = 1
      AND p.dia >= '2010-01-01'
      AND p.dia < '2011-09-01'
),
tudo AS (
    SELECT 'Todos' AS grupo, coorte, dias_ate_voltar FROM primeira
    UNION ALL
    SELECT regiao, coorte, dias_ate_voltar FROM primeira
),
-- uma linha por coorte e uma linha "todas" por grupo
recortes AS (
    SELECT grupo, coorte, dias_ate_voltar FROM tudo
    UNION ALL
    SELECT grupo, 'todas', dias_ate_voltar FROM tudo
)
SELECT
    grupo,
    coorte,
    COUNT(*)                                                       AS clientes_novos,
    SUM(dias_ate_voltar <= 90)                                     AS voltaram_90d,
    ROUND(100.0 * SUM(dias_ate_voltar <= 90) / COUNT(*), 1)        AS pct_voltaram_90d,
    ROUND(100.0 * SUM(dias_ate_voltar > 90) / COUNT(*), 1)         AS pct_voltaram_depois,
    ROUND(100.0 * SUM(dias_ate_voltar IS NULL) / COUNT(*), 1)      AS pct_nunca_voltaram,
    ROUND(AVG(CASE WHEN dias_ate_voltar <= 90 THEN dias_ate_voltar END), 1)
                                                                   AS dias_medios_ate_voltar
FROM recortes
GROUP BY grupo, coorte
ORDER BY grupo, coorte = 'todas' DESC, coorte;

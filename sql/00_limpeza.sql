-- Limpeza: marca o motivo de cada linha da base bruta e cria a tabela vendas
-- só com as linhas que contam como venda de produto a cliente identificado.
-- Cada linha recebe UM motivo, o primeiro que se aplica, na ordem abaixo:
--   1. duplicada: linha idêntica a outra (as duas abas da planilha repetem
--      1 a 9/12/2010, e há linhas repetidas dentro de cada aba)
--   2. cancelamento: fatura que começa com "C"
--   3. compra desfeita: linha de venda que tem um cancelamento igual (mesmo
--      cliente, produto, preço e quantidade com sinal trocado). Cada
--      cancelamento desfaz uma venda só: a 1ª venda casa com o 1º
--      cancelamento, a 2ª com o 2º, e assim por diante. Sem isso, pedidos
--      enormes que foram cancelados contariam como receita.
--   4. código de serviço: frete (POST, DOT, C2), manual (M), desconto (D),
--      amostras (S), ajuste de dívida (B), tarifas (BANK CHARGES, AMAZONFEE,
--      CRUK), ajustes, testes e vale-presente (gift_0001_*). Não são produtos.
--   5. quantidade ou preço <= 0 (ajustes de estoque, avarias, brindes)
--   6. sem Customer ID (não dá para seguir o cliente)
-- Valores em libras esterlinas (£), como na base.
DROP TABLE IF EXISTS marcado;
CREATE TABLE marcado AS
WITH numerado AS (
    SELECT
        b.*,
        -- função de janela: numera as cópias de uma mesma linha
        ROW_NUMBER() OVER (
            PARTITION BY fatura, codigo, descricao, quantidade, data, preco, cliente, pais
            ORDER BY linha
        ) AS copia
    FROM bruto b
),
-- funções de janela: numeram vendas e cancelamentos iguais para casar 1 a 1
venda_candidata AS (
    SELECT linha, cliente, codigo, quantidade, preco,
           ROW_NUMBER() OVER (PARTITION BY cliente, codigo, quantidade, preco
                              ORDER BY data, linha) AS n
    FROM numerado
    WHERE copia = 1 AND fatura NOT LIKE 'C%' AND cliente IS NOT NULL AND quantidade > 0
),
cancelamento AS (
    SELECT cliente, codigo, -quantidade AS quantidade, preco,
           ROW_NUMBER() OVER (PARTITION BY cliente, codigo, quantidade, preco
                              ORDER BY data, linha) AS n
    FROM numerado
    WHERE copia = 1 AND fatura LIKE 'C%' AND cliente IS NOT NULL AND quantidade < 0
),
desfeita AS (
    SELECT v.linha
    FROM venda_candidata v
    JOIN cancelamento c
      ON c.cliente = v.cliente AND c.codigo = v.codigo
     AND c.quantidade = v.quantidade AND c.preco = v.preco AND c.n = v.n
)
SELECT
    *,
    CASE
        WHEN copia > 1 THEN '1. Linha duplicada'
        WHEN fatura LIKE 'C%' THEN '2. Cancelamento (fatura C)'
        WHEN linha IN (SELECT linha FROM desfeita) THEN '3. Venda desfeita por cancelamento'
        WHEN UPPER(codigo) IN ('POST', 'DOT', 'C2', 'M', 'D', 'S', 'B', 'BANK CHARGES',
                               'AMAZONFEE', 'CRUK', 'PADS', 'ADJUST', 'ADJUST2',
                               'TEST001', 'TEST002')
             OR codigo LIKE 'gift\_0001%' ESCAPE '\'
            THEN '4. Código de serviço (frete, taxa, ajuste)'
        WHEN quantidade <= 0 OR preco <= 0 THEN '5. Quantidade ou preço <= 0'
        WHEN cliente IS NULL THEN '6. Sem Customer ID'
    END AS motivo
FROM numerado;

DROP TABLE IF EXISTS vendas;
CREATE TABLE vendas AS
SELECT
    fatura,
    codigo,
    descricao,
    quantidade,
    data,
    preco,
    quantidade * preco AS receita,
    cliente,
    pais
FROM marcado
WHERE motivo IS NULL;

-- um registro por cliente: data e país da primeira compra na base.
-- A região do cliente (Reino Unido ou outros) é a do país da primeira compra.
DROP TABLE IF EXISTS clientes;
CREATE TABLE clientes AS
WITH ordenado AS (
    SELECT
        cliente, data, pais,
        ROW_NUMBER() OVER (PARTITION BY cliente ORDER BY data, fatura) AS ordem
    FROM vendas
)
SELECT
    cliente,
    data                          AS primeira_compra,
    strftime('%Y-%m', data)       AS coorte,
    CASE WHEN pais = 'United Kingdom' THEN 'Reino Unido' ELSE 'Outros países' END AS regiao
FROM ordenado
WHERE ordem = 1;

-- dias de compra de cada cliente (duas faturas no mesmo dia contam como uma
-- visita), com a receita do dia
DROP TABLE IF EXISTS compras;
CREATE TABLE compras AS
SELECT
    v.cliente,
    date(v.data)          AS dia,
    COUNT(DISTINCT v.fatura) AS faturas,
    SUM(v.receita)        AS receita
FROM vendas v
GROUP BY v.cliente, date(v.data);

CREATE INDEX ix_vendas_cliente ON vendas (cliente);
CREATE INDEX ix_compras_cliente ON compras (cliente, dia);
CREATE INDEX ix_clientes ON clientes (cliente);

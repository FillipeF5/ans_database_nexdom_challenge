
-- 1. Volumetria geral por camada (Bronze, Silver e Gold)
SELECT 'bronze' AS camada, 'operadoras_ativas' AS tabela, COUNT(*) AS total_registros FROM bronze.operadoras_registro_ativo
UNION ALL
SELECT 'bronze', 'operadoras_canceladas', COUNT(*) FROM bronze.operadoras_registro_cancelado
UNION ALL
SELECT 'bronze', 'igr', COUNT(*) FROM bronze.igr
UNION ALL
SELECT 'bronze', 'resolutividade', COUNT(*) FROM bronze.taxa_de_resolutividade
UNION ALL
SELECT 'silver', 'dim_operadoras', COUNT(*) FROM silver.dim_operadoras
UNION ALL
SELECT 'silver', 'fato_igr', COUNT(*) FROM silver.fato_igr
UNION ALL
SELECT 'silver', 'fato_resolutividade', COUNT(*) FROM silver.fato_resolutividade
UNION ALL
SELECT 'gold', 'dim_operadoras_gold', COUNT(*) FROM gold.dim_operadoras_gold
UNION ALL
SELECT 'gold', 'fato_igr_gold', COUNT(*) FROM gold.fato_igr_gold
UNION ALL
SELECT 'gold', 'fato_resolutividade_gold', COUNT(*) FROM gold.fato_resolutividade_gold
UNION ALL
SELECT 'gold', 'vw_desempenho_operadoras', COUNT(*) FROM gold.vw_desempenho_operadoras;


-- 2. Unicidade de chave primaria na dimensao de operadoras (Gold)
SELECT
    registro_ans,
    COUNT(*) AS qtd_ocorrencias
FROM gold.dim_operadoras_gold
GROUP BY registro_ans
HAVING COUNT(*) > 1;


-- 3. Unicidade de grao na fato IGR (registro_ans + competencia)
SELECT
    registro_ans,
    competencia,
    COUNT(*) AS qtd_ocorrencias
FROM gold.fato_igr_gold
GROUP BY registro_ans, competencia
HAVING COUNT(*) > 1;


-- 4. Unicidade de grao na fato Resolutividade (registro_ans + competencia)
SELECT
    registro_ans,
    competencia,
    COUNT(*) AS qtd_ocorrencias
FROM gold.fato_resolutividade_gold
GROUP BY registro_ans, competencia
HAVING COUNT(*) > 1;


-- 5. Integridade referencial: registros de IGR sem correspondencia na dimensao de operadoras
SELECT
    f.registro_ans,
    COUNT(*) AS registros_orfaos
FROM gold.fato_igr_gold f
LEFT JOIN gold.dim_operadoras_gold d
    ON f.registro_ans = d.registro_ans
WHERE d.registro_ans IS NULL
GROUP BY f.registro_ans;


-- 6. Integridade referencial: registros de Resolutividade sem correspondencia na dimensao de operadoras
SELECT
    f.registro_ans,
    COUNT(*) AS registros_orfaos
FROM gold.fato_resolutividade_gold f
LEFT JOIN gold.dim_operadoras_gold d
    ON f.registro_ans = d.registro_ans
WHERE d.registro_ans IS NULL
GROUP BY f.registro_ans;

-- 7. Checagem de nulos em campos obrigatorios da dimensao e fatos
SELECT
    SUM(CASE WHEN registro_ans IS NULL THEN 1 ELSE 0 END) AS nulos_registro_ans,
    SUM(CASE WHEN razao_social IS NULL OR TRIM(razao_social) = '' THEN 1 ELSE 0 END) AS nulos_razao_social,
    SUM(CASE WHEN situacao_cadastral IS NULL THEN 1 ELSE 0 END) AS nulos_situacao
FROM gold.dim_operadoras_gold;


-- 8. Validacao de dominio e limites numericos (IGR, reclamacoes e beneficiarios)
SELECT
    COUNT(*) AS total_linhas,
    SUM(CASE WHEN igr < 0 THEN 1 ELSE 0 END) AS igr_negativo,
    SUM(CASE WHEN qtd_reclamacoes < 0 THEN 1 ELSE 0 END) AS reclamacoes_negativas,
    SUM(CASE WHEN qtd_beneficiarios <= 0 THEN 1 ELSE 0 END) AS beneficiarios_zerados_ou_negativos
FROM gold.fato_igr_gold;


-- 9. Validacao de dominio percentual na taxa de resolutividade (esperado entre 0 e 100)
SELECT
    COUNT(*) AS total_linhas,
    MIN(taxa_resolutividade) AS min_taxa,
    MAX(taxa_resolutividade) AS max_taxa,
    SUM(CASE WHEN taxa_resolutividade < 0 OR taxa_resolutividade > 100 THEN 1 ELSE 0 END) AS fora_intervalo_0_100
FROM gold.fato_resolutividade_gold;


-- 10. Cobertura temporal (competencias disponiveis e consistencia entre fatos e view consolidada)
SELECT
    competencia,
    COUNT(DISTINCT registro_ans) AS operadoras_distintas,
    COUNT(*) AS total_registros
FROM gold.vw_desempenho_operadoras
GROUP BY competencia
ORDER BY competencia DESC;
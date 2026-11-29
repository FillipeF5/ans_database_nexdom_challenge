from pathlib import Path
import duckdb

from config import DB_PATH

GOLD_EXPORT_DIR = Path("data/gold")


def run_gold() -> None:
    GOLD_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(DB_PATH))

    try:
        conn.execute("CREATE SCHEMA IF NOT EXISTS gold;")

        # 1. Dimensão de operadoras (1 linha por registro_ans)
        conn.execute("""
            CREATE OR REPLACE TABLE gold.dim_operadoras_gold AS
            WITH ranked_ops AS (
                SELECT
                    registro_ans,
                    cnpj_padronizado AS cnpj,
                    RAZAO_SOCIAL AS razao_social,
                    NOME_FANTASIA AS nome_fantasia,
                    MODALIDADE AS modalidade,
                    _status_registro AS status_registro,
                    DATA_REGISTRO_ANS AS data_registro_ans,
                    DATA_DESCREDENCIAMENTO AS data_descredenciamento,
                    MOTIVO_DO_DESCREDENCIAMENTO AS motivo_descredenciamento,
                    REGIAO_DE_COMERCIALIZACAO AS regiao_comercializacao_cod,
                    regiao_comercializacao_desc,
                    CIDADE AS cidade,
                    UF AS uf,
                    CEP AS cep,
                    DDD AS ddd,
                    TELEFONE AS telefone,
                    ENDERECO_ELETRONICO AS email,
                    REPRESENTANTE AS representante,
                    CARGO_REPRESENTANTE AS cargo_representante,
                    COALESCE(acreditada, FALSE) AS acreditada,
                    acreditacao_Nivel_Acreditacao AS acreditacao_nivel,
                    acreditacao_Inicio_Validade AS acreditacao_inicio_validade,
                    acreditacao_Fim_Validade AS acreditacao_fim_validade,
                    acreditacao_Prazo_validade AS acreditacao_prazo_validade,
                    acreditacao_Entidade_Acreditadora AS acreditacao_entidade,
                    acreditacao_Reacreditada AS acreditacao_reacreditada,
                    ROW_NUMBER() OVER (
                        PARTITION BY registro_ans
                        ORDER BY
                            CASE WHEN _status_registro = 'ATIVO' THEN 0 ELSE 1 END,
                            DATA_REGISTRO_ANS DESC NULLS LAST
                    ) AS rn
                FROM silver.dim_operadoras
                WHERE registro_ans IS NOT NULL
            )
            SELECT * EXCLUDE (rn)
            FROM ranked_ops
            WHERE rn = 1;
        """)

        # 2. Fato IGR (beneficiários reclamantes na competência e porte por SIB)
        conn.execute("""
            CREATE OR REPLACE TABLE gold.fato_igr_gold AS
            SELECT
                registro_ans,
                RAZAO_SOCIAL AS razao_social_igr,
                COBERTURA AS cobertura,
                PORTE_OPERADORA AS porte_operadora,
                TRIM(CAST(COMPETENCIA AS VARCHAR)) AS competencia,
                TRIM(CAST(COMPETENCIA_BENEFICIARIO AS VARCHAR)) AS competencia_beneficiario,
                DT_ATUALIZACAO AS dt_atualizacao_igr,
                COALESCE(qtd_reclamacoes_int, 0) AS qtd_reclamacoes,
                COALESCE(qtd_beneficiarios_int, 0) AS qtd_beneficiarios_reclamantes,
                igr_num AS igr
            FROM silver.fato_igr
            WHERE registro_ans IS NOT NULL;
        """)

        # 3. Fato Resolutividade (TR por competência e natureza NIP)
        conn.execute("""
            CREATE OR REPLACE TABLE gold.fato_resolutividade_gold AS
            SELECT
                registro_ans,
                NM_RAZAO_SOCIAL AS razao_social_tr,
                TP_NATUREZA AS tp_natureza,
                TRIM(CAST(CD_COMPETENCIA AS VARCHAR)) AS competencia,
                DT_ATUALIZACAO AS dt_atualizacao_tr,
                COALESCE(nr_numerador_int, 0) AS nr_numerador,
                COALESCE(nr_denominador_int, 0) AS nr_denominador,
                vl_tr_num AS vl_tr
            FROM silver.fato_resolutividade
            WHERE registro_ans IS NOT NULL;
        """)

        # 4. Visão consolidada para análises comparativas, ranking, correlação e outliers
        conn.execute("""
            CREATE OR REPLACE VIEW gold.vw_desempenho_operadoras AS
            WITH igr_agg AS (
                SELECT
                    registro_ans,
                    competencia,
                    MAX(porte_operadora) AS porte_operadora,
                    SUM(qtd_reclamacoes) AS total_reclamacoes,
                    SUM(qtd_beneficiarios_reclamantes) AS total_beneficiarios_reclamantes,
                    AVG(igr) AS igr_medio,
                    MAX(igr) AS igr_maximo
                FROM gold.fato_igr_gold
                GROUP BY 1, 2
            ),
            tr_agg AS (
                SELECT
                    registro_ans,
                    competencia,
                    SUM(nr_numerador) AS total_numerador,
                    SUM(nr_denominador) AS total_denominador,
                    AVG(vl_tr) AS tr_media,
                    AVG(CASE WHEN LOWER(tp_natureza) LIKE '%não%' OR LOWER(tp_natureza) LIKE '%nao%' THEN vl_tr END) AS tr_nao_assistencial_media,
                    AVG(CASE WHEN LOWER(tp_natureza) NOT LIKE '%não%' AND LOWER(tp_natureza) NOT LIKE '%nao%' THEN vl_tr END) AS tr_assistencial_media
                FROM gold.fato_resolutividade_gold
                GROUP BY 1, 2
            ),
            periodos AS (
                SELECT registro_ans, competencia FROM igr_agg
                UNION
                SELECT registro_ans, competencia FROM tr_agg
            )
            SELECT
                p.registro_ans,
                p.competencia,
                d.razao_social,
                d.nome_fantasia,
                d.modalidade,
                d.status_registro,
                d.uf,
                d.regiao_comercializacao_cod,
                d.regiao_comercializacao_desc,
                d.acreditada,
                COALESCE(i.porte_operadora, 'Não informado') AS porte_operadora,
                COALESCE(i.total_reclamacoes, 0) AS total_reclamacoes,
                COALESCE(i.total_beneficiarios_reclamantes, 0) AS total_beneficiarios_reclamantes,
                i.igr_medio,
                i.igr_maximo,
                COALESCE(t.total_numerador, 0) AS total_numerador,
                COALESCE(t.total_denominador, 0) AS total_denominador,
                t.tr_media,
                t.tr_assistencial_media,
                t.tr_nao_assistencial_media
            FROM periodos p
            LEFT JOIN gold.dim_operadoras_gold d
              ON p.registro_ans = d.registro_ans
            LEFT JOIN igr_agg i
              ON p.registro_ans = i.registro_ans
             AND p.competencia = i.competencia
            LEFT JOIN tr_agg t
              ON p.registro_ans = t.registro_ans
             AND p.competencia = t.competencia;
        """)

        # Exportação em Parquet para consumo simples e rápido no Power BI
        for table_name in (
            "dim_operadoras_gold",
            "fato_igr_gold",
            "fato_resolutividade_gold",
            "vw_desempenho_operadoras",
        ):
            out_file = GOLD_EXPORT_DIR / f"{table_name}.parquet"
            conn.execute(
                f"COPY (SELECT * FROM gold.{table_name}) TO '{out_file.as_posix()}' (FORMAT PARQUET);"
            )

        print("[GOLD] Tabelas e visão criadas no schema 'gold' e exportadas para data/gold/*.parquet.")
    finally:
        conn.close()


if __name__ == "__main__":
    run_gold()
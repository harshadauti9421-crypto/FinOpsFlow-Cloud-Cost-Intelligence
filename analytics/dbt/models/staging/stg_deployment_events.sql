{{ config(materialized='table') }}
-- Staging table for clearly labelled demonstration deployment events.
SELECT
    CAST(deployment_id AS VARCHAR) AS deployment_id,
    CAST(dataset_scope AS VARCHAR) AS dataset_scope,
    CAST(DeploymentDate AS DATE) AS deployment_date,
    CAST(ServiceName AS VARCHAR) AS service_name,
    CAST(Environment AS VARCHAR) AS environment,
    CAST(ReleaseVersion AS VARCHAR) AS release_version,
    CAST(Description AS VARCHAR) AS description,
    CAST(is_demonstration_data AS BOOLEAN) AS is_demonstration_data,
    CAST(data_classification AS VARCHAR) AS data_classification
FROM read_csv_auto('{{ var("deployments_csv_path") }}', header=true)

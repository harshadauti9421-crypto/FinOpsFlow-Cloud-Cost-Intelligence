-- Staging model for Microsoft FinOps Toolkit ResourceTypes reference metadata.
SELECT
    LOWER(TRIM(CAST(ResourceType AS VARCHAR))) AS resource_type,
    CAST(SingularDisplayName AS VARCHAR) AS resource_display_name,
    CAST(PluralDisplayName AS VARCHAR) AS resource_plural_name,
    CAST(IsPreview AS BOOLEAN) AS is_preview
FROM read_csv_auto('{{ var("resource_types_csv_path") }}', header=true)
WHERE ResourceType IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(CAST(ResourceType AS VARCHAR))) ORDER BY SingularDisplayName) = 1

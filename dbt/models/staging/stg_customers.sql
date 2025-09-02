WITH unioned AS (
  SELECT 'A'::text AS system, * FROM staging.customers_a
  UNION ALL
  SELECT 'B'::text AS system, * FROM staging.customers_b
)
SELECT system, source_record_id, first_name, last_name, email, phone,
       address1, address2, city, state, postal_code, country_code, updated_at
FROM unioned

CREATE TABLE silver AS
SELECT trim(iso_code) AS iso, trim(country) AS country,
       try_cast(year AS INTEGER) AS year,
       try_cast(electricity_generation_twh AS DOUBLE) AS generation,
       try_cast(renewables_electricity_share_pct AS DOUBLE) AS renewables,
       try_cast(total_energy_per_capita_kwh AS DOUBLE) AS perCapita,
       try_cast(electricity_carbon_intensity_gco2eq_per_kwh AS DOUBLE) AS carbon
FROM raw
WHERE regexp_full_match(trim(iso_code), '[A-Z]{3}')
  AND try_cast(year AS INTEGER) BETWEEN 1990 AND year(current_date)
ORDER BY iso, year;

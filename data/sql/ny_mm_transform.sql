-- ===== New York Mega Millions (sorted) =====
DELETE FROM cln_mm WHERE source = 'ny';

INSERT INTO cln_mm (draw_date, source, ball_order, n1, n2, n3, n4, n5, mb, multiplier)
SELECT
	substr("Draw Date", 7, 4) || '-' || substr("Draw Date", 1, 2) || '-' || substr("Draw Date", 4, 2) AS draw_date,
	'ny' AS source,
	'sorted' AS ball_order,
	CAST(substr("Winning Numbers", 1, 2) AS INTEGER) AS n1,
	CAST(substr("Winning Numbers", 4, 2) AS INTEGER) AS n2,
	CAST(substr("Winning Numbers", 7, 2) AS INTEGER) AS n3,
	CAST(substr("Winning Numbers", 10, 2) AS INTEGER) AS n4,
	CAST(substr("Winning Numbers", 13, 2) AS INTEGER) AS n5,
	CAST("Mega Ball" AS INTEGER) AS mb,
	CAST("Multiplier" AS INTEGER) AS multiplier
FROM stg_ny_mm;

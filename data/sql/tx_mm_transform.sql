-- ===== Texas Mega Millions (machine drop order) =====
DELETE FROM cln_mm WHERE source = 'tx';

INSERT INTO cln_mm (draw_date, source, ball_order, n1, n2, n3, n4, n5, mb, multiplier)
SELECT
	printf('%04d-%02d-%02d', "3", "1", "2") AS draw_date,
	'tx' AS source,
	'drawn' AS ball_order,
	CAST("4" AS INTEGER) AS n1,
	CAST("5" AS INTEGER) AS n2,
	CAST("6" AS INTEGER) AS n3,
	CAST("7" AS INTEGER) AS n4,
	CAST("8" AS INTEGER) AS n5,
	CAST("9" AS INTEGER) AS mb,
	CAST("10" AS INTEGER) AS multiplier
FROM stg_tx_mm;

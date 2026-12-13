-- ===== New York =====
DELETE FROM cln_pb WHERE source = 'ny';

INSERT INTO cln_pb (draw_date, drawing, source, ball_order, n1, n2, n3, n4, n5, pb, multiplier)

SELECT
	substr("Draw Date", 7, 4) || '-' || substr("Draw Date", 1, 2) || '-' || substr("Draw Date", 4, 2) AS draw_date,
	'main' AS drawing,
	'ny' AS source,
	'sorted' AS ball_order,
	CAST(substr("Winning Numbers", 1, 2) AS INTEGER) AS n1,
	CAST(substr("Winning Numbers", 4, 2) AS INTEGER) AS n2,
	CAST(substr("Winning Numbers", 7, 2) AS INTEGER) AS n3,
	CAST(substr("Winning Numbers", 10, 2) AS INTEGER) AS n4,
	CAST(substr("Winning Numbers", 13, 2) AS INTEGER) AS n5,
	CAST(substr("Winning Numbers", 16, 2) AS INTEGER) AS pb,	
	CAST("Multiplier" AS INTEGER) AS multiplier	
FROM stg_ny_pb

UNION ALL

SELECT
	substr("Draw Date", 7, 4) || '-' || substr("Draw Date", 1, 2) || '-' || substr("Draw Date", 4, 2) AS draw_date,
	'double_play' AS drawing,
	'ny' AS source,
	'sorted' AS ball_order,
	CAST(substr("double_play_winning_numbers", 1, 2) AS INTEGER) AS n1,
	CAST(substr("double_play_winning_numbers", 4, 2) AS INTEGER) AS n2,
	CAST(substr("double_play_winning_numbers", 7, 2) AS INTEGER) AS n3,
	CAST(substr("double_play_winning_numbers", 10, 2) AS INTEGER) AS n4,
	CAST(substr("double_play_winning_numbers", 13, 2) AS INTEGER) AS n5,
	CAST(substr("double_play_winning_numbers", 16, 2) AS INTEGER) AS pb,
	NULL AS multiplier
FROM stg_ny_pb
WHERE "double_play_winning_numbers" IS NOT NULL;
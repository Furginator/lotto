-- ===== Missouri =====
DELETE FROM cln_pb WHERE source = 'mo';

INSERT INTO cln_pb (draw_date, drawing, source, ball_order, n1, n2, n3, n4, n5, pb, multiplier)

SELECT
	substr("Draw Date", 7, 4) || '-' || substr("Draw Date", 4, 2) || '-' || substr("Draw Date", 1, 2) AS draw_date,
	'main' AS drawing,
	'mo' AS source,
	CASE
		WHEN "Numbers As Drawn" = "Numbers In Order" THEN 'sorted'
		ELSE 'drawn'
	END AS ball_order,	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[0]') AS n1,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[1]') AS n2,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[2]') AS n3,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[3]') AS n4,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[4]') AS n5,
	CAST("PB" AS INTEGER) AS pb,	
	CAST(NULLIF("PP", '0') AS INTEGER) AS multiplier	
FROM stg_mo_pb

UNION ALL

SELECT
	substr("Draw Date", 7, 4) || '-' || substr("Draw Date", 4, 2) || '-' || substr("Draw Date", 1, 2) AS draw_date,
	'double_play' AS drawing,
	'mo' AS source,
	CASE
		WHEN "Numbers As Drawn.1" = "Numbers In Order.1" THEN 'sorted'
		ELSE 'drawn'
	END AS ball_order,
	json_extract('[' || replace("Numbers As Drawn.1", '--', ',') || ']', '$[0]') AS n1,
	json_extract('[' || replace("Numbers As Drawn.1", '--', ',') || ']', '$[1]') AS n2,
	json_extract('[' || replace("Numbers As Drawn.1", '--', ',') || ']', '$[2]') AS n3,
	json_extract('[' || replace("Numbers As Drawn.1", '--', ',') || ']', '$[3]') AS n4,
	json_extract('[' || replace("Numbers As Drawn.1", '--', ',') || ']', '$[4]') AS n5,
	CAST("PB.1" AS INTEGER) AS pb,
	NULL AS multiplier
FROM stg_mo_pb
WHERE "PB.1" <> '-';
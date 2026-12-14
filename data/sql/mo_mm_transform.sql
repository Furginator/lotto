-- ===== Missouri Mega Millions (drawn and sorted) =====
-- Dates look like '11-Dec-26' or '2-Feb-10': day, month name, 2-digit year (all 2010+).
-- Month number trick: each name sits 3 letters apart in 'JanFeb...Dec',
-- so (position + 2) / 3 gives 1 for Jan, 2 for Feb, ... 12 for Dec.
DELETE FROM cln_mm WHERE source = 'mo';

INSERT INTO cln_mm (draw_date, source, ball_order, n1, n2, n3, n4, n5, mb, multiplier)
SELECT
	printf('20%s-%02d-%02d',
		substr(d, instr(d, '-') + 5, 2),
		(instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(d, instr(d, '-') + 1, 3)) + 2) / 3,
		CAST(substr(d, 1, instr(d, '-') - 1) AS INTEGER)
	) AS draw_date,
	'mo' AS source,
	CASE
		WHEN "Numbers As Drawn" = "Numbers In Order" THEN 'sorted'
		ELSE 'drawn'
	END AS ball_order,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[0]') AS n1,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[1]') AS n2,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[2]') AS n3,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[3]') AS n4,
	json_extract('[' || replace("Numbers As Drawn", '--', ',') || ']', '$[4]') AS n5,
	CAST("MB" AS INTEGER) AS mb,
	CAST("MP" AS INTEGER) AS multiplier
FROM (SELECT "Draw Date" AS d, * FROM stg_mo_mm);

-- Mega Millions data-quality checks (same checks as review for Powerball)
DROP VIEW IF EXISTS review_mm;

CREATE VIEW review_mm AS

SELECT x.draw_date,
	'no draw order' AS reason,
	'no source has drop order' AS detail
FROM (
	SELECT draw_date
	FROM cln_mm
	GROUP BY draw_date
	HAVING SUM(ball_order = 'drawn') = 0
) AS x

UNION ALL

SELECT a.draw_date,
	'sources disagree' AS reason,
	a.source || ' vs ' || b.source AS detail
FROM cln_mm AS a
JOIN cln_mm AS b
  ON b.draw_date = a.draw_date
 AND a.source < b.source
WHERE NOT (
        a.n1 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n2 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n3 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n4 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n5 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.mb = b.mb
)

UNION ALL

SELECT a.draw_date,
	'drop order differs' AS reason,
	a.source || ' vs ' || b.source AS detail
FROM cln_mm AS a
JOIN cln_mm AS b
  ON b.draw_date = a.draw_date
 AND a.source < b.source
WHERE a.ball_order = 'drawn' AND b.ball_order = 'drawn'
  AND (a.n1 <> b.n1 OR a.n2 <> b.n2 OR a.n3 <> b.n3 OR a.n4 <> b.n4 OR a.n5 <> b.n5)

UNION ALL

SELECT c.draw_date,
	'out of range' AS reason,
	c.source || ': ball number outside of rules range' AS detail
FROM cln_mm AS c
JOIN mm_rules AS r
  ON c.draw_date BETWEEN r.start_date AND COALESCE(r.end_date, '9999-12-31')
WHERE c.n1 < 1 OR c.n1 > r.white_max
   OR c.n2 < 1 OR c.n2 > r.white_max
   OR c.n3 < 1 OR c.n3 > r.white_max
   OR c.n4 < 1 OR c.n4 > r.white_max
   OR c.n5 < 1 OR c.n5 > r.white_max
   OR c.mb < 1 OR c.mb > r.mb_max

UNION ALL

SELECT c.draw_date,
	'no rules period' AS reason,
	c.source || ': date not covered by mm_rules' AS detail
FROM cln_mm AS c
LEFT JOIN mm_rules AS r
  ON c.draw_date BETWEEN r.start_date AND COALESCE(r.end_date, '9999-12-31')
WHERE r.start_date IS NULL;

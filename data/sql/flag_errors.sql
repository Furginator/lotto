DROP VIEW IF EXISTS review;

CREATE VIEW IF NOT EXISTS review AS

SELECT x.draw_date, x.drawing,
	'no draw order' AS reason,
	'needs video check' AS detail
FROM (
	SELECT draw_date, drawing
	FROM cln_pb
	GROUP BY draw_date, drawing
	HAVING SUM(ball_order = 'drawn') = 0
) AS x
LEFT JOIN verify_order AS v
  ON v.draw_date = x.draw_date AND v.drawing = x.drawing
WHERE v.draw_date IS NULL


UNION ALL

SELECT v.draw_date, v.drawing,
       'video order differs' AS reason,
       c.source || ': ' || c.n1 || ' ' || c.n2 || ' ' || c.n3 || ' ' || c.n4 || ' ' || c.n5 AS detail
FROM verify_order AS v
JOIN cln_pb AS c
  ON c.draw_date = v.draw_date AND c.drawing = v.drawing
WHERE (c.ball_order = 'drawn'
  AND (c.n1 <> v.n1 OR c.n2 <> v.n2 OR c.n3 <> v.n3 OR c.n4 <> v.n4 OR c.n5 <> v.n5))
  OR c.pb <> v.pb

UNION ALL  
  
SELECT a.draw_date, a.drawing,
       'sources disagree' AS reason,
       a.source || ' vs ' || b.source AS detail
FROM cln_pb AS a
JOIN cln_pb AS b
  ON b.draw_date = a.draw_date AND b.drawing = a.drawing
 AND a.source < b.source
WHERE NOT (
        a.n1 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n2 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n3 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n4 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.n5 IN (b.n1, b.n2, b.n3, b.n4, b.n5)
    AND a.pb = b.pb
)

UNION ALL

SELECT draw_date, drawing,
       'multiplier is 1' AS reason,
       source || ': unclear early Power Play value' AS detail
FROM cln_pb
WHERE multiplier = 1

UNION ALL

SELECT c.draw_date, c.drawing,
  'out of range' AS reason,
  c.source || ': ball number outside of rules range' AS detail
FROM cln_pb AS c
JOIN pb_rules AS r
  ON c.draw_date BETWEEN r.start_date AND COALESCE(r.end_date, '9999-12-31')
WHERE c.n1 < 1 OR c.n1 > r.white_max
  OR  c.n2 < 1 OR c.n2 > r.white_max
  OR  c.n3 < 1 OR c.n3 > r.white_max
  OR  c.n4 < 1 OR c.n4 > r.white_max
  OR  c.n5 < 1 OR c.n5 > r.white_max
  OR  c.pb < 1 OR c.pb > r.pb_max;
DROP VIEW IF EXISTS pb_draws;

CREATE VIEW IF NOT EXISTS pb_draws AS

WITH balls AS (
    SELECT draw_date, drawing, n1 AS ball FROM cln_pb
    UNION
    SELECT draw_date, drawing, n2 FROM cln_pb
    UNION
    SELECT draw_date, drawing, n3 FROM cln_pb
    UNION
    SELECT draw_date, drawing, n4 FROM cln_pb
    UNION
    SELECT draw_date, drawing, n5 FROM cln_pb
),

ranked AS (
	SELECT draw_date, drawing, ball,
		ROW_NUMBER() OVER (PARTITION BY draw_date, drawing ORDER BY ball) AS pos
	FROM balls
),

sorted AS (
	SELECT draw_date, drawing,
		MAX(CASE WHEN pos = 1 THEN ball END) AS s1,
		MAX(CASE WHEN pos = 2 THEN ball END) AS s2,
		MAX(CASE WHEN pos = 3 THEN ball END) AS s3,
		MAX(CASE WHEN pos = 4 THEN ball END) AS s4,
		MAX(CASE WHEN pos = 5 THEN ball END) AS s5
	FROM ranked
	GROUP BY draw_date, drawing
),

candidates AS (
	SELECT draw_date, drawing, n1, n2, n3, n4, n5,
		'video' AS order_from, 1 AS priority
	FROM verify_order
	WHERE method = 'human'
	
	UNION ALL
	
	SELECT draw_date, drawing, n1, n2, n3, n4, n5,
		source AS order_from,
		CASE source WHEN 'tx' THEN 2 ELSE 3 END AS priority
	FROM cln_pb
	WHERE ball_order = 'drawn'
),

best AS (
	SELECT *,
		ROW_NUMBER() OVER (PARTITION BY draw_date, drawing ORDER BY priority) AS rn
	FROM candidates
),

facts AS (
	SELECT draw_date, drawing,
		MAX(pb) AS pb,
		MAX(multiplier) AS multiplier,
		GROUP_CONCAT(source, ',' ORDER BY source) AS sources
	FROM cln_pb
	GROUP BY draw_date, drawing
)

SELECT s.draw_date, s.drawing,
	s.s1, s.s2, s.s3, s.s4, s.s5,
	b.n1 AS d1, b.n2 AS d2, b.n3 AS d3, b.n4 AS b4, b.n5 AS d5,
	b.order_from,
	f.pb, f.multiplier, f.sources
FROM sorted AS s
JOIN facts AS f
ON f.draw_date = s.draw_date AND f.drawing = s.drawing
LEFT JOIN best AS b
ON b.draw_date = s.draw_date AND b.drawing = s.drawing AND b.rn = 1;
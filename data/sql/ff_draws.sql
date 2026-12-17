-- Florida Fantasy 5 gold view: one row per drawing, sorted (s1-s5) and drop order (d1-d5).
-- Same columns as pb_draws / mm_draws so the same Python code works; pb and multiplier stay empty.
-- One source (the Florida Lottery), so there's nothing to rank.
DROP VIEW IF EXISTS ff_draws;

CREATE VIEW ff_draws AS

WITH balls AS (
    SELECT draw_date, drawing, n1 AS ball FROM cln_ff
    UNION ALL SELECT draw_date, drawing, n2 FROM cln_ff
    UNION ALL SELECT draw_date, drawing, n3 FROM cln_ff
    UNION ALL SELECT draw_date, drawing, n4 FROM cln_ff
    UNION ALL SELECT draw_date, drawing, n5 FROM cln_ff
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
)

SELECT s.draw_date, s.drawing,
	s.s1, s.s2, s.s3, s.s4, s.s5,
	CASE WHEN c.ball_order = 'drawn' THEN c.n1 END AS d1,
	CASE WHEN c.ball_order = 'drawn' THEN c.n2 END AS d2,
	CASE WHEN c.ball_order = 'drawn' THEN c.n3 END AS d3,
	CASE WHEN c.ball_order = 'drawn' THEN c.n4 END AS d4,
	CASE WHEN c.ball_order = 'drawn' THEN c.n5 END AS d5,
	CASE WHEN c.ball_order = 'drawn' THEN c.source END AS order_from,
	NULL AS pb, NULL AS multiplier, c.source AS sources
FROM sorted AS s
JOIN cln_ff AS c
  ON c.draw_date = s.draw_date AND c.drawing = s.drawing;

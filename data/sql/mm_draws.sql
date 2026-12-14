-- Mega Millions gold view: one row per drawing, sorted (s1-s5) and drop order (d1-d5).
-- Every number comes from ONE trusted source per drawing: Texas, then Missouri,
-- then New York. (Mixing sources would let one source's typo add a sixth ball:
-- New York has 31 instead of 21 on 2011-09-23.)
-- Columns match pb_draws (drawing = 'main', Mega Ball in pb) so Python code works on both games.
DROP VIEW IF EXISTS mm_draws;

CREATE VIEW mm_draws AS

WITH ranked_sources AS (
	SELECT *,
		ROW_NUMBER() OVER (
			PARTITION BY draw_date
			ORDER BY CASE source WHEN 'tx' THEN 1 WHEN 'mo' THEN 2 ELSE 3 END
		) AS rn
	FROM cln_mm
),

best AS (
	SELECT * FROM ranked_sources WHERE rn = 1
),

balls AS (
    SELECT draw_date, n1 AS ball FROM best
    UNION ALL
    SELECT draw_date, n2 FROM best
    UNION ALL
    SELECT draw_date, n3 FROM best
    UNION ALL
    SELECT draw_date, n4 FROM best
    UNION ALL
    SELECT draw_date, n5 FROM best
),

ranked AS (
	SELECT draw_date, ball,
		ROW_NUMBER() OVER (PARTITION BY draw_date ORDER BY ball) AS pos
	FROM balls
),

sorted AS (
	SELECT draw_date,
		MAX(CASE WHEN pos = 1 THEN ball END) AS s1,
		MAX(CASE WHEN pos = 2 THEN ball END) AS s2,
		MAX(CASE WHEN pos = 3 THEN ball END) AS s3,
		MAX(CASE WHEN pos = 4 THEN ball END) AS s4,
		MAX(CASE WHEN pos = 5 THEN ball END) AS s5
	FROM ranked
	GROUP BY draw_date
),

all_sources AS (
	SELECT draw_date, GROUP_CONCAT(source, ',' ORDER BY source) AS sources
	FROM cln_mm
	GROUP BY draw_date
)

SELECT s.draw_date, 'main' AS drawing,
	s.s1, s.s2, s.s3, s.s4, s.s5,
	CASE WHEN b.ball_order = 'drawn' THEN b.n1 END AS d1,
	CASE WHEN b.ball_order = 'drawn' THEN b.n2 END AS d2,
	CASE WHEN b.ball_order = 'drawn' THEN b.n3 END AS d3,
	CASE WHEN b.ball_order = 'drawn' THEN b.n4 END AS d4,
	CASE WHEN b.ball_order = 'drawn' THEN b.n5 END AS d5,
	CASE WHEN b.ball_order = 'drawn' THEN b.source END AS order_from,
	b.mb AS pb, b.multiplier, a.sources
FROM sorted AS s
JOIN best AS b
  ON b.draw_date = s.draw_date
JOIN all_sources AS a
  ON a.draw_date = s.draw_date;

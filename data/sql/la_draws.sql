-- Lotto America gold view: one row per drawing, same columns as pb_draws / mm_draws.
-- Numbers come from MUSL's API, then powerball.com, North Dakota and West Virginia for any drawing
-- MUSL lacks; one whole row from one source, never mixed.
-- pb = the Star Ball, multiplier = the All Star Bonus. d1-d5 = drawn order (MUSL only).
-- Robert Furuglyas 2026-12-24
-- In loving memory of Patricia Furuglyas
DROP VIEW IF EXISTS la_draws;

CREATE VIEW la_draws AS

WITH ranked AS (
	SELECT *, ROW_NUMBER() OVER (PARTITION BY draw_date, drawing
		ORDER BY CASE source WHEN 'musl' THEN 1 WHEN 'pbcom' THEN 2 WHEN 'nd' THEN 3 ELSE 4 END) AS rn
	FROM cln_la
),

all_sources AS (
	SELECT draw_date, drawing, GROUP_CONCAT(source, ',' ORDER BY source) AS sources
	FROM cln_la
	GROUP BY draw_date, drawing
)

SELECT b.draw_date, b.drawing,
	b.n1 AS s1, b.n2 AS s2, b.n3 AS s3, b.n4 AS s4, b.n5 AS s5,
	b.d1, b.d2, b.d3, b.d4, b.d5, CASE WHEN b.ball_order = 'drawn' THEN b.source END AS order_from,
	b.star_ball AS pb, b.multiplier, a.sources
FROM ranked AS b
JOIN all_sources AS a ON a.draw_date = b.draw_date AND a.drawing = b.drawing
WHERE b.rn = 1;

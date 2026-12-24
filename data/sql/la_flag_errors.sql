-- Lotto America drawings to look at:
--   'sources disagree'      two copies of the same drawing differ in balls, Star Ball or All Star Bonus
--   'out of range'          a ball or Star Ball outside the rules in force that day, or balls not five different, rising
--   'not on powerball.com'  a state lists a drawing the game's own site doesn't have
--   'not from MUSL'         a drawing MUSL's API hasn't given (only once the MUSL read is complete)
--   'drawn order'           MUSL's drawn order isn't the same five different balls as its n1-n5
-- Jackpots are not compared: the sites round them differently.
-- Robert Furuglyas 2026-12-24
-- In loving memory of Patricia Furuglyas
DROP VIEW IF EXISTS la_flag_errors;

CREATE VIEW la_flag_errors AS

SELECT a.draw_date, a.drawing,
	'sources disagree' AS reason,
	a.source || ' vs ' || b.source AS detail
FROM cln_la AS a
JOIN cln_la AS b
  ON b.draw_date = a.draw_date AND b.drawing = a.drawing AND b.source > a.source
WHERE a.n1 <> b.n1 OR a.n2 <> b.n2 OR a.n3 <> b.n3 OR a.n4 <> b.n4 OR a.n5 <> b.n5
   OR a.star_ball <> b.star_ball
   OR (a.multiplier IS NOT NULL AND b.multiplier IS NOT NULL AND a.multiplier <> b.multiplier)

UNION ALL

SELECT c.draw_date, c.drawing, 'out of range', c.source
FROM cln_la AS c
LEFT JOIN la_rules AS r
  ON c.draw_date >= r.start_date AND (r.end_date IS NULL OR c.draw_date <= r.end_date)
WHERE r.start_date IS NULL
   OR NOT (c.n1 >= 1 AND c.n1 < c.n2 AND c.n2 < c.n3 AND c.n3 < c.n4 AND c.n4 < c.n5 AND c.n5 <= r.white_max)
   OR c.star_ball NOT BETWEEN 1 AND r.bonus_max
   OR (c.multiplier IS NOT NULL AND c.multiplier NOT BETWEEN 2 AND 5)

UNION ALL

SELECT c.draw_date, c.drawing, 'not on powerball.com', GROUP_CONCAT(c.source, ',')
FROM cln_la AS c
GROUP BY c.draw_date, c.drawing
HAVING SUM(c.source = 'pbcom') = 0

UNION ALL

SELECT c.draw_date, c.drawing, 'not from MUSL', GROUP_CONCAT(c.source, ',')
FROM cln_la AS c
WHERE (SELECT COUNT(*) FROM cln_la WHERE source = 'musl') > 0
  AND c.draw_date <= (SELECT MAX(draw_date) FROM cln_la WHERE source = 'musl')
GROUP BY c.draw_date, c.drawing
HAVING SUM(c.source = 'musl') = 0

UNION ALL

SELECT draw_date, drawing, 'drawn order', 'musl'
FROM cln_la
WHERE source = 'musl'
  AND (d1 IS NULL OR d2 IS NULL OR d3 IS NULL OR d4 IS NULL OR d5 IS NULL
       OR d1 NOT IN (n1, n2, n3, n4, n5) OR d2 NOT IN (n1, n2, n3, n4, n5) OR d3 NOT IN (n1, n2, n3, n4, n5)
       OR d4 NOT IN (n1, n2, n3, n4, n5) OR d5 NOT IN (n1, n2, n3, n4, n5)
       OR d1 IN (d2, d3, d4, d5) OR d2 IN (d3, d4, d5) OR d3 IN (d4, d5) OR d4 = d5);

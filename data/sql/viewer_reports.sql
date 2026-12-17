-- viewer_reports: every viewer drop-order report, checked against its drawing.
-- Built from cln_viewer_reports (loaded by src/fetch_reports.py).
--   issue   : why a report can't count (NULL = it's good)
--   counted : 1 for the report that counts; a reporter who reports the same
--             drawing more than once counts once, with their newest good report
-- Robert Furuglyas 2026-12-15
-- In loving memory of Patricia Furuglyas

DROP VIEW IF EXISTS viewer_reports;

CREATE VIEW viewer_reports AS
WITH draws AS (
    SELECT 'powerball' AS game, drawing, draw_date, s1, s2, s3, s4, s5
    FROM pb_draws WHERE drawing = 'main'
    UNION ALL
    SELECT 'mega_millions', drawing, draw_date, s1, s2, s3, s4, s5
    FROM mm_draws WHERE drawing = 'main'
    UNION ALL
    SELECT 'fantasy5', drawing, draw_date, s1, s2, s3, s4, s5   -- 'midday' or 'evening'
    FROM ff_draws
),
checked AS (
    SELECT
        r.submitted, r.game, r.drawing, r.draw_date, r.reporter,
        r.n1, r.n2, r.n3, r.n4, r.n5,
        CASE
            WHEN r.problem IS NOT NULL THEN r.problem
            WHEN d.draw_date IS NULL THEN 'no such drawing'
            -- five different numbers, each one of the drawing's five = the same set
            WHEN r.n1 NOT IN (d.s1, d.s2, d.s3, d.s4, d.s5)
              OR r.n2 NOT IN (d.s1, d.s2, d.s3, d.s4, d.s5)
              OR r.n3 NOT IN (d.s1, d.s2, d.s3, d.s4, d.s5)
              OR r.n4 NOT IN (d.s1, d.s2, d.s3, d.s4, d.s5)
              OR r.n5 NOT IN (d.s1, d.s2, d.s3, d.s4, d.s5)
                THEN 'numbers are not the drawing''s numbers'
        END AS issue
    FROM cln_viewer_reports AS r
    LEFT JOIN draws AS d
        ON d.game = r.game AND d.drawing = r.drawing AND d.draw_date = r.draw_date
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY game, drawing, draw_date, reporter, issue IS NULL
            ORDER BY submitted DESC
        ) AS pick
    FROM checked
)
SELECT
    submitted, game, drawing, draw_date, reporter, n1, n2, n3, n4, n5,
    CASE WHEN issue IS NULL AND pick > 1 THEN 'repeat from same reporter' ELSE issue END AS issue,
    CASE WHEN issue IS NULL AND pick = 1 THEN 1 ELSE 0 END AS counted
FROM ranked;

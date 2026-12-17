-- cln_ff: Florida Fantasy 5, one row per drawing, from stg_fl_ff (src/fetch_fantasy5.py).
-- drawing: since 2023-03-20 each date lists two drawings, evening first, then midday.
-- ball_order: the PDF lists balls in drawn order through early 2005, then low to high.
--   'drawn'  = the row is out of order (so it must be drawn order), or it's from before 2005-01-03,
--              when about 1 row in 120 is sorted, exactly the chance that drawn balls come out rising
--   'sorted' = everything else (from 2005-01-03 on the file switches over; all sorted from 2005-01-31)
-- Robert Furuglyas 2026-12-16
-- In loving memory of Patricia Furuglyas

DROP TABLE IF EXISTS cln_ff;

CREATE TABLE cln_ff (
    draw_date   TEXT     NOT NULL,  -- 'YYYY-MM-DD'
    drawing     TEXT     NOT NULL,  -- 'evening' or 'midday'
    source      TEXT     NOT NULL,  -- 'fl' = Florida Lottery winning numbers history PDF
    ball_order  TEXT     NOT NULL,  -- 'drawn' or 'sorted' (see above)
    n1 INTEGER NOT NULL, n2 INTEGER NOT NULL, n3 INTEGER NOT NULL, n4 INTEGER NOT NULL, n5 INTEGER NOT NULL,
    PRIMARY KEY (draw_date, drawing)
);

INSERT INTO cln_ff (draw_date, drawing, source, ball_order, n1, n2, n3, n4, n5)
SELECT
    draw_date,
    CASE WHEN lines = 2 AND line = 2 THEN 'midday' ELSE 'evening' END,
    'fl',
    CASE
        WHEN NOT (n1 < n2 AND n2 < n3 AND n3 < n4 AND n4 < n5) THEN 'drawn'
        WHEN draw_date < '2005-01-03' THEN 'drawn'
        ELSE 'sorted'
    END,
    n1, n2, n3, n4, n5
FROM stg_fl_ff;

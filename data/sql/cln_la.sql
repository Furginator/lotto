-- cln_la: Lotto America, one row per drawing per source, from src/fetch_lotto_america.py.
-- One game for every state that sells it (MUSL draws once, in Johnston, Iowa), so the sources are
-- copies of the same drawing; they are kept apart here and compared in la_flag_errors.
--   'musl'  = MUSL Game Service API, every drawing since 2017-11-15, with the drawn order
--   'pbcom' = powerball.com (MUSL's game site), every drawing since 2017-11-15
--   'nd'    = North Dakota Lottery, this year and last
--   'wv'    = West Virginia Lottery, the last 12 months
-- n1-n5 are always low to high, so the copies compare directly; d1-d5 hold the drawn order (MUSL only).
-- ball_order: 'drawn' for MUSL rows, 'sorted' for the rest.
-- Robert Furuglyas 2026-12-24
-- In loving memory of Patricia Furuglyas

DROP TABLE IF EXISTS cln_la;

CREATE TABLE cln_la (
    draw_date    TEXT     NOT NULL,  -- 'YYYY-MM-DD'
    drawing      TEXT     NOT NULL,  -- always 'main' (one drawing a night)
    source       TEXT     NOT NULL,  -- 'musl', 'pbcom', 'nd' or 'wv' (see above)
    ball_order   TEXT     NOT NULL,  -- 'drawn' (d1-d5 filled) or 'sorted'
    n1 INTEGER NOT NULL, n2 INTEGER NOT NULL, n3 INTEGER NOT NULL, n4 INTEGER NOT NULL, n5 INTEGER NOT NULL,
    d1 INTEGER, d2 INTEGER, d3 INTEGER, d4 INTEGER, d5 INTEGER,   -- in the order drawn
    star_ball    INTEGER  NOT NULL,  -- 1-10
    multiplier   INTEGER,            -- All Star Bonus, 2-5
    jackpot      REAL,               -- advertised jackpot, dollars
    cash_value   REAL,               -- MUSL and powerball.com only
    PRIMARY KEY (draw_date, drawing, source)
);

INSERT INTO cln_la
SELECT draw_date, 'main', 'musl', 'drawn', n1, n2, n3, n4, n5, d1, d2, d3, d4, d5, star_ball,
       NULLIF(all_star_bonus, ''), NULLIF(jackpot, ''), NULLIF(cash_value, '')
FROM stg_musl_la;

INSERT INTO cln_la
SELECT draw_date, 'main', 'pbcom', 'sorted', n1, n2, n3, n4, n5, NULL, NULL, NULL, NULL, NULL, star_ball,
       NULLIF(all_star_bonus, ''), jackpot_usd, cash_usd
FROM stg_pbcom_la;

INSERT INTO cln_la
SELECT draw_date, 'main', 'nd', 'sorted', n1, n2, n3, n4, n5, NULL, NULL, NULL, NULL, NULL, star_ball, all_star_bonus, jackpot_usd, NULL
FROM stg_nd_la;

INSERT INTO cln_la
SELECT draw_date, 'main', 'wv', 'sorted', n1, n2, n3, n4, n5, NULL, NULL, NULL, NULL, NULL, star_ball, all_star_bonus, jackpot_usd, NULL
FROM stg_wv_la;

-- Mega Millions clean table: one row per drawing per source (same design as cln_pb)
CREATE TABLE IF NOT EXISTS cln_mm (
    draw_date   TEXT     NOT NULL,  -- 'YYYY-MM-DD'
    source      TEXT     NOT NULL,  -- 'tx', 'ny', 'mo'
    ball_order  TEXT     NOT NULL DEFAULT 'sorted',  -- 'drawn' or 'sorted'
    n1          INTEGER  NOT NULL,
    n2          INTEGER  NOT NULL,
    n3          INTEGER  NOT NULL,
    n4          INTEGER  NOT NULL,
    n5          INTEGER  NOT NULL,
    mb          INTEGER  NOT NULL,  -- Mega Ball
    multiplier  INTEGER,            -- Megaplier; NULL when not offered
    PRIMARY KEY (draw_date, source)
);

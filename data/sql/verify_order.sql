CREATE TABLE IF NOT EXISTS verify_order (
    game        TEXT     NOT NULL DEFAULT 'powerball',  -- 'powerball' or 'mega_millions'
    draw_date   TEXT     NOT NULL,  -- 'YYYY-MM-DD', same format as cln_pb
    drawing     TEXT     NOT NULL,  -- 'main' or 'double_play'
    method      TEXT     NOT NULL,  -- 'human' or 'vision'
    n1          INTEGER	 NOT NULL,  -- first ball out
    n2          INTEGER  NOT NULL,
    n3          INTEGER	 NOT NULL,
    n4          INTEGER  NOT NULL,
    n5          INTEGER  NOT NULL,  -- last ball out
    pb          INTEGER  NOT NULL,
    checked_on  TEXT,            	-- date you checked it (optional)
    note        TEXT,            	-- free text (optional)
    PRIMARY KEY (game, draw_date, drawing, method)
);
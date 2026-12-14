-- Mega Millions rule periods. Ranges checked against cln_mm: each period's
-- highest white ball and Mega Ball match these limits exactly.
DROP TABLE IF EXISTS mm_rules;

CREATE TABLE mm_rules (
    start_date  TEXT     NOT NULL,  -- first day of this period, 'YYYY-MM-DD'
    end_date    TEXT,               -- last day; NULL = still in effect
    white_max   INTEGER  NOT NULL,  -- highest white ball
    mb_max      INTEGER  NOT NULL,  -- highest Mega Ball
    PRIMARY KEY (start_date)
);

INSERT INTO mm_rules (start_date, end_date, white_max, mb_max) VALUES
	('2002-05-17', '2005-06-21', 52, 52),   -- first Mega Millions drawing
	('2005-06-22', '2013-10-21', 56, 46),
	('2013-10-22', '2017-10-30', 75, 15),
	('2017-10-31', '2025-04-07', 70, 25),
	('2025-04-08', NULL, 70, 24);

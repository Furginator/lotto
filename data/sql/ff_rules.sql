-- Florida Fantasy 5 rule periods. Checked against cln_ff: the highest ball in each period
-- matches these limits, and the first ball above 26 is on 2001-07-16.
-- The midday drawing (from 2023-03-20) added a second drawing a day but didn't change the balls.
-- No bonus ball: bonus_max = 0.
DROP TABLE IF EXISTS ff_rules;

CREATE TABLE ff_rules (
    start_date  TEXT     NOT NULL,  -- first day of this period, 'YYYY-MM-DD'
    end_date    TEXT,               -- last day; NULL = still in effect
    white_max   INTEGER  NOT NULL,  -- highest ball
    bonus_max   INTEGER  NOT NULL,  -- no bonus ball in Fantasy 5
    PRIMARY KEY (start_date)
);

INSERT INTO ff_rules (start_date, end_date, white_max, bonus_max) VALUES
	('1995-01-02', '2001-07-15', 26, 0),   -- first drawing in the Florida Lottery's history file
	('2001-07-16', NULL, 36, 0);

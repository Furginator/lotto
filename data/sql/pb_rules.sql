DROP TABLE IF EXISTS pb_rules;

CREATE TABLE IF NOT EXISTS pb_rules (
    start_date  TEXT  	NOT NULL,  -- first day of this period, 'YYYY-MM-DD'
    end_date    TEXT,            -- last day; NULL = still in effect
    white_max   INTEGER NOT NULL,  -- highest white ball
    pb_max      INTEGER NOT NULL,  -- highest Powerball
    PRIMARY KEY (start_date)
);

INSERT INTO pb_rules (start_date, end_date, white_max, pb_max) VALUES
	('1992-04-22', '1997-11-04', 45, 45),
	('1997-11-05', '2002-10-08', 49, 42),
	('2002-10-09', '2005-08-27', 53, 42),
	('2005-08-28', '2009-01-06', 55, 42),
	('2009-01-07', '2012-01-14', 59, 39),
	('2012-01-15', '2015-10-06', 59, 35),
	('2015-10-07', NULL, 69, 26);
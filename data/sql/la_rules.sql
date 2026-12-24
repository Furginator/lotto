-- Lotto America rule periods. The balls never changed: 5 of 52 plus a Star Ball from 1 to 10.
-- The period break is how the drawing is done: ball machines until 2023-04-17, then a digital
-- draw system (powerball.com, "Lotto America moves to digital drawings": two systems, one picked
-- by coin flip before each drawing). Monday drawings were added on 2022-07-18 (before then
-- Wednesday and Saturday); that changed the schedule, not the balls, so it is not a period.
-- Robert Furuglyas 2026-12-24
-- In loving memory of Patricia Furuglyas
DROP TABLE IF EXISTS la_rules;

CREATE TABLE la_rules (
    start_date   TEXT     NOT NULL,  -- first day of this period, 'YYYY-MM-DD'
    end_date     TEXT,               -- last day; NULL = still in effect
    white_max    INTEGER  NOT NULL,  -- highest white ball
    bonus_max    INTEGER  NOT NULL,  -- highest Star Ball
    draw_method  TEXT     NOT NULL,  -- 'ball machine' or 'digital'
    PRIMARY KEY (start_date)
);

INSERT INTO la_rules (start_date, end_date, white_max, bonus_max, draw_method) VALUES
	('2017-11-15', '2023-04-16', 52, 10, 'ball machine'),   -- first drawing of today's game
	('2023-04-17', NULL, 52, 10, 'digital');

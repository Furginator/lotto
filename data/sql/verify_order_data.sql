-- Hand-entered video checks. Made by src/export_verify.py: edit the database, then re-export.
INSERT OR REPLACE INTO verify_order (game, draw_date, drawing, method, n1, n2, n3, n4, n5, pb, checked_on, note) VALUES
	('powerball', '2012-12-12', 'main', 'human', 36, 25, 44, 8, 10, 28, '2026-12-12', 'TX order confirmed'),
	('powerball', '2021-08-23', 'double_play', 'human', 3, 63, 28, 34, 39, 25, '2026-12-12', NULL),
	('powerball', '2023-08-26', 'double_play', 'human', 63, 64, 54, 1, 19, 15, '2026-12-12', NULL),
	('powerball', '2023-08-28', 'double_play', 'human', 23, 24, 48, 61, 64, 4, '2026-12-12', NULL),
	('powerball', '2026-11-18', 'double_play', 'human', 6, 48, 4, 8, 55, 19, '2026-12-12', NULL),
	('powerball', '2026-11-18', 'main', 'human', 31, 18, 51, 43, 62, 12, '2026-12-12', NULL);

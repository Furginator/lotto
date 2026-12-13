BEGIN TRANSACTION;
CREATE TABLE IF NOT EXISTS "cln_pb" (
	"draw_date"	TEXT NOT NULL,
	"drawing"	TEXT NOT NULL,
	"source"	TEXT NOT NULL,
	"ball_order"	TEXT NOT NULL DEFAULT 'sorted',
	"n1"	INTEGER NOT NULL,
	"n2"	INTEGER NOT NULL,
	"n3"	INTEGER NOT NULL,
	"n4"	INTEGER NOT NULL,
	"n5"	INTEGER NOT NULL,
	"pb"	INTEGER NOT NULL,
	"multiplier"	INTEGER,
	PRIMARY KEY("draw_date","drawing","source")
);
COMMIT;

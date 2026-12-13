BEGIN TRANSACTION;
CREATE TABLE IF NOT EXISTS "verify_order" (
	"draw_date"	TEXT NOT NULL,
	"drawing"	TEXT NOT NULL,
	"method"	TEXT NOT NULL,
	"n1"	INTEGER NOT NULL,
	"n2"	INTEGER NOT NULL,
	"n3"	INTEGER NOT NULL,
	"n4"	INTEGER NOT NULL,
	"n5"	INTEGER NOT NULL,
	"pb"	INTEGER NOT NULL,
	"checked_on"	TEXT,
	"note"	TEXT,
	PRIMARY KEY("draw_date","drawing","method")
);
COMMIT;

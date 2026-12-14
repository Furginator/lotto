-- draw_videos: one official YouTube video per drawing.
-- Built from cln_videos (loaded by src/fetch_videos.py).
-- A few dates have more than one upload (a re-post or a fix): keep the newest one.
-- Robert Furuglyas 2026-12-14
-- In loving memory of Patricia Furuglyas

DROP VIEW IF EXISTS draw_videos;

CREATE VIEW draw_videos AS
WITH ranked AS (
    SELECT
        game,
        drawing,
        draw_date,
        video_id,
        title,
        published,
        ROW_NUMBER() OVER (
            PARTITION BY game, drawing, draw_date
            ORDER BY published DESC
        ) AS pick
    FROM cln_videos
)
SELECT game, drawing, draw_date, video_id, title, published
FROM ranked
WHERE pick = 1;

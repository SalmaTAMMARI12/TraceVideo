-- Index sur les colonnes filtrées à chaque analyse. Script idempotent.
-- PostgreSQL n'indexe pas automatiquement les clés étrangères.

-- ORB : image de référence la plus proche d'un instant donné.
CREATE INDEX IF NOT EXISTS idx_frames_video ON frames(video_id, t_ms);
-- Contrôle du son : empreintes d'une vidéo dans un passage donné.
CREATE INDEX IF NOT EXISTS idx_fingerprints_video ON audio_fingerprints(video_id, t_ms);
-- Transcription d'une vidéo.
CREATE INDEX IF NOT EXISTS idx_subtitles_video ON subtitles(video_id, origin, start_ms);
-- Décisions humaines d'une analyse.
CREATE INDEX IF NOT EXISTS idx_reviews_query ON reviews(query_id);

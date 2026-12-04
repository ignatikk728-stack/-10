-- Последние 20 измерений.
SELECT id, session_id, measured_at, noise_percent, noise_level
FROM measurement_history
ORDER BY measured_at DESC, id DESC
LIMIT 20;

-- Минимум, среднее, максимум и число превышений по каждому сеансу.
SELECT s.id, s.started_at, s.ended_at, COUNT(h.id) AS sample_count,
       MIN(h.noise_percent) AS minimum,
       ROUND(AVG(h.noise_percent), 1) AS average,
       MAX(h.noise_percent) AS maximum,
       COUNT(CASE WHEN h.noise_level = 'high' THEN 1 END) AS high_count
FROM monitoring_sessions AS s
LEFT JOIN measurement_history AS h ON h.session_id = s.id
GROUP BY s.id
ORDER BY s.id DESC;

-- Измерения, при которых сработал индикатор зуммера.
SELECT session_id, measured_at, noise_percent
FROM measurement_history
WHERE noise_level = 'high'
ORDER BY measured_at DESC, id DESC;

# ERD системы контроля уровня шума

```mermaid
erDiagram
    monitoring_sessions ||--o{ measurements : "содержит"
    monitoring_sessions {
        INTEGER id PK
        TEXT started_at
        TEXT ended_at
        INTEGER medium_threshold
        INTEGER high_threshold
    }
    measurements {
        INTEGER id PK
        INTEGER session_id FK
        TEXT measured_at
        INTEGER noise_percent
    }
```

Сеанс может содержать от нуля до нескольких измерений. Каждое измерение относится к одному сеансу. Пока сеанс открыт, `ended_at` пустое. Представление `measurement_history` определяет категорию каждого измерения по порогам его сеанса.

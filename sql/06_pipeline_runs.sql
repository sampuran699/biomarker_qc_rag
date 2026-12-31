
CREATE TABLE IF NOT EXISTS pipeline_runs (

    run_id UUID PRIMARY KEY,

    start_time TIMESTAMP NOT NULL,

    end_time TIMESTAMP,

    duration_seconds NUMERIC(10, 3),

    pipeline_status VARCHAR(20) NOT NULL,

    python_qc_status VARCHAR(20),

    sql_qc_status VARCHAR(20),

    error_count INTEGER DEFAULT 0,

    warning_count INTEGER DEFAULT 0,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT valid_pipeline_status
        CHECK (
            pipeline_status IN (
                'RUNNING',
                'SUCCESS',
                'FAILED'
            )
        )
);

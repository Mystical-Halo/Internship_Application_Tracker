CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    location TEXT,
    work_mode TEXT CHECK (work_mode IN ('In office', 'Hybrid', 'Remote')),
    posting_url TEXT,
    status TEXT NOT NULL DEFAULT 'Saved'
        CHECK (status IN ('Saved','Applied','Interviewing','Offer','Rejected','Withdrawn')),
    applied_on TEXT,
    interview_at TEXT,
    offer_received_on TEXT,
    notes TEXT,
    favorite INTEGER NOT NULL DEFAULT 0,
    expires_on TEXT,
    hourly_salary TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

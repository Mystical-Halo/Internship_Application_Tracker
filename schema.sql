CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    location TEXT,
    posting_url TEXT,
    status TEXT NOT NULL DEFAULT 'Saved'
        CHECK (status IN ('Saved','Applied','Interviewing','Offer','Rejected','Withdrawn')),
    applied_on TEXT,
    follow_up_on TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

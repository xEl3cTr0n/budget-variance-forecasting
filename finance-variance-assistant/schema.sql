PRAGMA foreign_keys = ON;

CREATE TABLE cost_centers (
    code TEXT PRIMARY KEY,
    department TEXT NOT NULL UNIQUE
);

CREATE TABLE monthly_spend (
    month TEXT NOT NULL,
    cost_center TEXT NOT NULL REFERENCES cost_centers(code),
    budget_usd INTEGER NOT NULL CHECK (budget_usd >= 0),
    actual_usd INTEGER NOT NULL CHECK (actual_usd >= 0),
    PRIMARY KEY (month, cost_center)
);

CREATE VIEW department_variances AS
SELECT s.month, s.cost_center, c.department, s.budget_usd, s.actual_usd,
       s.actual_usd - s.budget_usd AS variance_usd
FROM monthly_spend AS s
JOIN cost_centers AS c ON c.code = s.cost_center;

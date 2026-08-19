-- Total rows in each table
SELECT COUNT(*) FROM companies;
SELECT COUNT(*) FROM profitandloss;
SELECT COUNT(*) FROM balancesheet;
SELECT COUNT(*) FROM cashflow;
SELECT COUNT(*) FROM financial_ratios;

-- Companies with most Profit & Loss years
SELECT company_id, COUNT(*) AS years
FROM profitandloss
GROUP BY company_id
ORDER BY years DESC;

-- Companies with less than 5 years
SELECT company_id, COUNT(*) AS years
FROM profitandloss
GROUP BY company_id
HAVING COUNT(*) < 5;

-- Check duplicate company-year
SELECT company_id, year, COUNT(*)
FROM profitandloss
GROUP BY company_id, year
HAVING COUNT(*) > 1;

-- Foreign key validation
PRAGMA foreign_key_check;

-- Integrity check
PRAGMA integrity_check;
-- Proagromark DB Initialization
-- Runs once on first PostgreSQL container start

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable pg_trgm for fuzzy search
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Enable unaccent for search normalization
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Confirm
SELECT 'Proagromark DB initialized successfully.' AS status;

-- Migration: Tambah kolom audit untuk link_publikasi
-- Jalankan di PostgreSQL: psql -h 10.133.21.24 -p 5433 -U bpsdemak -d bps_rag3321 -f migrate_add_link_audit_columns.sql

BEGIN;

-- 1. link_source: sumber link ('api' | 'pattern' | 'manual')
ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_source VARCHAR(20) DEFAULT 'pattern';

-- 2. link_status: status validasi ('valid' | 'invalid' | 'unknown')
ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_status VARCHAR(20) DEFAULT 'unknown';

-- 3. link_last_checked: kapan terakhir divalidasi
ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_last_checked TIMESTAMPTZ;

-- 4. link_verified_at: kapan terakhir diverifikasi valid (200 OK)
ALTER TABLE publications 
ADD COLUMN IF NOT EXISTS link_verified_at TIMESTAMPTZ;

-- Index untuk query cepat
CREATE INDEX IF NOT EXISTS idx_publications_link_status ON publications(link_status);
CREATE INDEX IF NOT EXISTS idx_publications_link_source ON publications(link_source);

COMMIT;

-- Verifikasi
SELECT column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_name = 'publications' 
  AND column_name IN ('link_source', 'link_status', 'link_last_checked', 'link_verified_at')
ORDER BY column_name;
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS app_user (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  phone_e164 TEXT UNIQUE,
  display_name TEXT,
  role TEXT NOT NULL DEFAULT 'traveler',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS partner_org (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  org_type TEXT NOT NULL,
  trust_tier SMALLINT NOT NULL DEFAULT 2,
  contact_info JSONB,
  is_verified BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS incident_report (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  reported_by UUID REFERENCES app_user(id),
  source_type TEXT NOT NULL,
  partner_org_id UUID REFERENCES partner_org(id),
  incident_type TEXT NOT NULL,
  severity SMALLINT NOT NULL CHECK (severity BETWEEN 1 AND 5),
  direction TEXT,
  description TEXT,
  event_time TIMESTAMPTZ NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  geom GEOMETRY(Point, 4326) NOT NULL,
  gps_accuracy_m DOUBLE PRECISION,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  status TEXT NOT NULL DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS incident_report_geom_gix ON incident_report USING GIST (geom);

CREATE TABLE IF NOT EXISTS incident_event (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_incident_type TEXT NOT NULL,
  centroid GEOMETRY(Point, 4326) NOT NULL,
  first_seen_at TIMESTAMPTZ NOT NULL,
  last_seen_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  confidence_score NUMERIC(5,2) NOT NULL DEFAULT 0.0,
  confidence_level TEXT NOT NULL DEFAULT 'low',
  verification_state TEXT NOT NULL DEFAULT 'unverified',
  active BOOLEAN NOT NULL DEFAULT TRUE,
  attributes JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS incident_event_centroid_gix ON incident_event USING GIST (centroid);

CREATE TABLE IF NOT EXISTS incident_event_report (
  incident_event_id UUID REFERENCES incident_event(id) ON DELETE CASCADE,
  incident_report_id UUID REFERENCES incident_report(id) ON DELETE CASCADE,
  match_distance_m DOUBLE PRECISION,
  match_time_diff_seconds INT,
  PRIMARY KEY (incident_event_id, incident_report_id)
);

CREATE TABLE IF NOT EXISTS confidence_event (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  incident_event_id UUID REFERENCES incident_event(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  old_score NUMERIC(5,2),
  new_score NUMERIC(5,2) NOT NULL,
  delta NUMERIC(5,2) NOT NULL,
  reason TEXT,
  factors JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS route_snapshot (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  origin_label TEXT NOT NULL,
  destination_label TEXT NOT NULL,
  origin_geom GEOMETRY(Point, 4326) NOT NULL,
  destination_geom GEOMETRY(Point, 4326) NOT NULL,
  departure_time TIMESTAMPTZ NOT NULL,
  total_distance_m DOUBLE PRECISION NOT NULL,
  eta_seconds INT NOT NULL,
  polyline GEOMETRY(LineString, 4326) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS route_risk_assessment (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  route_snapshot_id UUID REFERENCES route_snapshot(id) ON DELETE CASCADE,
  computed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  risk_score NUMERIC(5,2) NOT NULL,
  risk_band TEXT NOT NULL,
  factors JSONB NOT NULL,
  model_version TEXT NOT NULL,
  ttl_expires_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS trip_session (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id),
  route_snapshot_id UUID REFERENCES route_snapshot(id),
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  status TEXT NOT NULL DEFAULT 'active',
  checkin_interval_minutes INT NOT NULL DEFAULT 20
);

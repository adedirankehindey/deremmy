from datetime import timedelta
from sqlalchemy import text


def ingest_incident(db, payload):
    insert_sql = text("""
    INSERT INTO incident_report
      (reported_by, source_type, partner_org_id, incident_type, severity, direction, description, event_time, geom, gps_accuracy_m)
    VALUES
      (:reported_by, :source_type, :partner_org_id, :incident_type, :severity, :direction, :description, :event_time,
       ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), :gps_accuracy_m)
    RETURNING id
    """)
    report_id = db.execute(insert_sql, {
        "reported_by": str(payload.reported_by) if payload.reported_by else None,
        "source_type": payload.source_type,
        "partner_org_id": str(payload.partner_org_id) if payload.partner_org_id else None,
        "incident_type": payload.incident_type,
        "severity": payload.severity,
        "direction": payload.direction,
        "description": payload.description,
        "event_time": payload.event_time,
        "lon": payload.longitude,
        "lat": payload.latitude,
        "gps_accuracy_m": payload.gps_accuracy_m,
    }).scalar_one()

    cluster_incident_report(db, str(report_id))
    db.commit()
    return report_id


def cluster_incident_report(db, report_id: str):
    report = db.execute(text("""
      SELECT id, incident_type, event_time, severity, source_type, geom
      FROM incident_report WHERE id = :rid
    """), {"rid": report_id}).mappings().one()

    candidate = db.execute(text("""
      SELECT e.id,
             ST_Distance(e.centroid::geography, r.geom::geography) AS dist
      FROM incident_event e
      JOIN incident_report r ON r.id = :rid
      WHERE e.active = TRUE
        AND e.canonical_incident_type = r.incident_type
        AND e.last_seen_at > r.event_time - interval '6 hours'
        AND ST_DWithin(e.centroid::geography, r.geom::geography, 10000)
      ORDER BY dist ASC
      LIMIT 1
    """), {"rid": report_id}).mappings().first()

    if candidate:
      event_id = candidate["id"]
      db.execute(text("""
        INSERT INTO incident_event_report (incident_event_id, incident_report_id, match_distance_m, match_time_diff_seconds)
        VALUES (:event_id, :rid, :dist, 0)
        ON CONFLICT DO NOTHING
      """), {"event_id": event_id, "rid": report_id, "dist": float(candidate["dist"])})
      db.execute(text("""
        UPDATE incident_event
        SET last_seen_at = now(),
            centroid = (SELECT ST_Centroid(ST_Collect(r.geom))
                        FROM incident_report r
                        JOIN incident_event_report ier ON ier.incident_report_id = r.id
                        WHERE ier.incident_event_id = :event_id)
        WHERE id = :event_id
      """), {"event_id": event_id})
    else:
      event_id = db.execute(text("""
        INSERT INTO incident_event (canonical_incident_type, centroid, first_seen_at, last_seen_at, expires_at)
        SELECT incident_type, geom, event_time, now(), now() + interval '6 hours'
        FROM incident_report WHERE id = :rid
        RETURNING id
      """), {"rid": report_id}).scalar_one()
      db.execute(text("""
        INSERT INTO incident_event_report (incident_event_id, incident_report_id)
        VALUES (:event_id, :rid)
      """), {"event_id": event_id, "rid": report_id})

    _recompute_confidence(db, event_id)


def _recompute_confidence(db, event_id: str):
    agg = db.execute(text("""
      SELECT COUNT(*) AS report_count,
             COALESCE(MAX(CASE WHEN ir.source_type IN ('partner','agency') THEN 1 ELSE 0 END),0) AS verified,
             AVG(ir.severity)::float AS severity_avg
      FROM incident_event_report ier
      JOIN incident_report ir ON ir.id = ier.incident_report_id
      WHERE ier.incident_event_id = :event_id
    """), {"event_id": event_id}).mappings().one()

    count = int(agg["report_count"])
    score = min(100, count * 20 + int((agg["severity_avg"] or 1) * 8) + (25 if agg["verified"] else 0))
    level = "low" if score < 40 else "medium" if score < 70 else "high" if score < 90 else "very_high"

    old = db.execute(text("SELECT confidence_score FROM incident_event WHERE id=:id"), {"id": event_id}).scalar_one()
    db.execute(text("""
      UPDATE incident_event
      SET confidence_score=:score,
          confidence_level=:level,
          verification_state = CASE WHEN :verified = 1 THEN 'verified_partner' ELSE 'corroborated' END
      WHERE id=:id
    """), {"score": score, "level": level, "verified": agg["verified"], "id": event_id})

    db.execute(text("""
      INSERT INTO confidence_event (incident_event_id, event_type, old_score, new_score, delta, reason, factors)
      VALUES (:id, 'report_added', :old_score, :new_score, :delta, 'automatic recompute',
              jsonb_build_object('report_count', :count, 'verified', :verified))
    """), {"id": event_id, "old_score": old, "new_score": score, "delta": score - float(old or 0), "count": count, "verified": agg["verified"]})

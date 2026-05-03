from sqlalchemy import text


def score_route(db, route_id: str, departure_time):
    cached = db.execute(text("""
      SELECT id, risk_score, risk_band, factors
      FROM route_risk_assessment
      WHERE route_snapshot_id = :route_id
        AND ttl_expires_at > now()
      ORDER BY computed_at DESC
      LIMIT 1
    """), {"route_id": route_id}).mappings().first()

    if cached:
        return {"cached": True, **cached}

    row = db.execute(text("""
      SELECT COUNT(*)::int AS incident_count,
             COALESCE(AVG(e.confidence_score),0)::float AS avg_conf,
             COALESCE(AVG((e.attributes->>'severity')::float),3)::float AS sev
      FROM route_snapshot r
      LEFT JOIN incident_event e
        ON e.active = TRUE
       AND e.expires_at > now()
       AND ST_DWithin(e.centroid::geography, r.polyline::geography, 2000)
      WHERE r.id = :route_id
    """), {"route_id": route_id}).mappings().one()

    hour = departure_time.hour
    time_risk = 25 if hour >= 19 or hour <= 5 else 5
    recent_incident = min(100, row["incident_count"] * 12 + row["avg_conf"] * 0.6)
    historical = min(100, row["incident_count"] * 8)

    score = round(min(100, 0.35 * recent_incident + 0.25 * historical + 0.15 * time_risk + 0.25 * 35), 2)
    band = "low" if score <= 25 else "guarded" if score <= 50 else "high" if score <= 75 else "severe"

    factors = {
        "incident_count_near_route": row["incident_count"],
        "avg_confidence": row["avg_conf"],
        "time_risk": time_risk,
    }

    created = db.execute(text("""
      INSERT INTO route_risk_assessment (route_snapshot_id, risk_score, risk_band, factors, model_version, ttl_expires_at)
      VALUES (:route_id, :score, :band, CAST(:factors AS jsonb), 'v1.0.0', now() + interval '10 minutes')
      RETURNING id
    """), {"route_id": route_id, "score": score, "band": band, "factors": str(factors).replace("'", '"')}).scalar_one()

    db.commit()
    return {"cached": False, "id": created, "risk_score": score, "risk_band": band, "factors": factors}

"""Simple polling worker that clusters pending reports."""
import time
from sqlalchemy import text

from app.db.session import SessionLocal
from app.services.incident_service import cluster_incident_report


def run_worker(poll_seconds: int = 10):
    while True:
        db = SessionLocal()
        try:
            rows = db.execute(text("""
                SELECT id FROM incident_report
                WHERE status = 'pending'
                ORDER BY received_at ASC
                LIMIT 50
            """)).scalars().all()

            for rid in rows:
                cluster_incident_report(db, str(rid))
                db.execute(text("UPDATE incident_report SET status='merged' WHERE id=:id"), {"id": rid})

            db.commit()
        finally:
            db.close()

        time.sleep(poll_seconds)


if __name__ == '__main__':
    run_worker()

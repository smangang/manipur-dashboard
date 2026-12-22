"""Loads job notices. Safe to run repeatedly."""

import csv
from datetime import date

from sqlalchemy import Connection, text

from app.config import BACKEND_DIR

READINGS = BACKEND_DIR / "seeds" / "advert_readings.csv"


def read_advert_readings() -> dict[str, dict]:
    """Facts read by eye from scanned adverts, keyed by the SHA-256 of the exact PDF.

    A replaced PDF has another hash, so an old reading never describes a new document.
    """
    with READINGS.open(encoding="utf-8", newline="") as handle:
        return {
            row["document_sha256"]: {
                "department": row["department"] or None,
                "vacancies": int(row["vacancies"]) if row["vacancies"] else None,
                "qualification": row["qualification"] or None,
                "pay_scale": row["pay_scale"] or None,
                "notification_date": date.fromisoformat(row["notification_date"]),
                "last_date": date.fromisoformat(row["last_date"]),
            }
            for row in csv.DictReader(handle)
        }


def load_jobs(rows: list[dict], conn: Connection) -> int:
    """Upsert validated rows. Rows a person has verified are left untouched."""
    if not rows:
        return 0
    # A department or notice date found later is part of the key, so move the existing row to its
    # new key first. Otherwise the same notice would appear twice.
    conn.execute(
        text("""
            UPDATE core.jobs j SET department = :department, notification_date = :notification_date
            WHERE source_id = :source_id AND post_name = :post_name
              AND notification_url = :notification_url AND NOT is_verified
              AND NOT EXISTS (
                SELECT 1 FROM core.jobs k
                WHERE k.source_id = :source_id AND k.post_name = :post_name
                  AND k.department IS NOT DISTINCT FROM CAST(:department AS text)
                  AND k.notification_date IS NOT DISTINCT FROM CAST(:notification_date AS date))
        """),
        rows,
    )
    return conn.execute(
        text("""
            INSERT INTO core.jobs AS j
              (post_name, department, district, vacancies, qualification, pay_scale,
               notification_date, last_date, apply_url, notification_url, needs_review,
               source_id, source_url, fetched_at)
            VALUES
              (:post_name, :department, :district, :vacancies, :qualification, :pay_scale,
               :notification_date, :last_date, :apply_url, :notification_url, :needs_review,
               :source_id, :source_url, :fetched_at)
            ON CONFLICT (post_name, department, notification_date, source_id) DO UPDATE SET
              district = excluded.district, vacancies = excluded.vacancies,
              qualification = excluded.qualification, pay_scale = excluded.pay_scale,
              last_date = excluded.last_date, apply_url = excluded.apply_url,
              notification_url = excluded.notification_url, needs_review = excluded.needs_review,
              source_url = excluded.source_url, fetched_at = excluded.fetched_at,
              updated_at = now()
            WHERE NOT j.is_verified
        """),
        rows,
    ).rowcount

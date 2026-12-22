"""A reproducible, offline review-capacity experiment, separate from payment decisions."""
import os
from pathlib import Path

import numpy as np
from sqlalchemy import (CheckConstraint, Column, Float, Integer, MetaData, String,
                        Table, create_engine, delete, text)

RUN_ID = "sandbox-forest-v1"
SQL = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
metadata = MetaData()
samples = Table(
    "fs_review_samples", metadata,
    Column("run_id", String(48), primary_key=True),
    Column("cohort", String(12), primary_key=True),
    Column("day_no", Integer, primary_key=True),
    Column("sample_id", Integer, primary_key=True),
    Column("tie_key", Integer, nullable=False),
    Column("amount", Float, nullable=False),
    Column("model_score", Float, nullable=False),
    Column("outcome", Integer, nullable=False),
    CheckConstraint("amount > 0 AND amount <= 1000000"),
    CheckConstraint("model_score >= 0 AND model_score <= 1"),
    CheckConstraint("cohort IN ('validation','test') AND day_no > 0"),
    CheckConstraint("outcome IN (0,1)"),
)
daily = Table(
    "fs_review_daily", metadata,
    Column("run_id", String(48), primary_key=True),
    Column("cohort", String(12), primary_key=True),
    Column("day_no", Integer, primary_key=True),
    Column("budget", Integer, primary_key=True),
    *[Column(k, Integer, nullable=False) for k in
      ("transactions", "fraud_cases", "reviews", "model_found", "amount_found", "overlap")],
    CheckConstraint("reviews <= budget AND reviews <= transactions"),
    CheckConstraint("model_found <= reviews AND amount_found <= reviews"),
    CheckConstraint("model_found <= fraud_cases AND amount_found <= fraud_cases"),
)


def generate_batches(model, generate):
    """Create fresh scenarios with seeds disjoint from the original training run."""
    for day in range(1, 15):
        cohort = "validation" if day <= 7 else "test"
        x, y = generate(1000, seed=41000 + day)
        scores = model.predict_proba(x)[:, 1]
        if not (np.isfinite(scores).all() and np.isfinite(x).all() and np.isin(y, [0, 1]).all()):
            raise ValueError(f"Invalid simulation input for day {day}")
        ties = np.random.default_rng(81000 + day).permutation(len(y))
        yield [dict(cohort=cohort, day_no=day, sample_id=i, tie_key=int(ties[i]),
                    amount=float(x[i, 0]), model_score=float(scores[i]), outcome=int(y[i]))
               for i in range(len(y))]


def refresh(engine, batches, run_id=RUN_ID):
    """Replace only this experiment inside a single transaction. Any bad batch rolls it back."""
    with engine.begin() as db:
        metadata.create_all(db)
        for table in (daily, samples):
            db.execute(delete(table).where(table.c.run_id == run_id))
        for batch in batches:
            if not batch:
                raise ValueError("An empty review day cannot be ranked.")
            db.execute(samples.insert(), [dict(row, run_id=run_id) for row in batch])
        rows = [dict(row) for row in db.execute(text(SQL), {"run_id": run_id}).mappings()]
        if not rows:
            raise ValueError("No evaluation data available.")
        db.execute(daily.insert(), [dict(row, run_id=run_id) for row in rows])
        return rows


def evaluate_capacity(model, generate, output_dir):
    url = os.getenv("REVIEW_DATABASE_URL") or f"sqlite:///{(output_dir / 'review_lab.sqlite3').as_posix()}"
    engine = create_engine(url)
    try:
        rows = refresh(engine, generate_batches(model, generate))
        return {
            "run_id": RUN_ID,
            "model": "Sandbox Random Forest",
            "source": "Independent synthetic sandbox queues",
            "fixed_budget": 100,
            "days": rows,
        }
    finally:
        engine.dispose()

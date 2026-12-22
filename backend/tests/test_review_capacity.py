"""Tests for the new synthetic experiment and review controls."""
import csv
import io
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal, Transaction, User
from app.main import app
from app.security import access_token

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ml.review_capacity import refresh, daily, samples

client = TestClient(app)


def batch(n=30):
    return [dict(cohort='validation', day_no=1, sample_id=i, tie_key=i, amount=100+i,
                 model_score=(n-i)/n, outcome=int(i<4)) for i in range(n)]


def test_sql_top_k_is_replayable_and_does_not_use_labels():
    engine = create_engine('sqlite://')
    result = refresh(engine, [batch()])
    assert refresh(engine, [batch()]) == result
    assert (result[0]['reviews'], result[0]['model_found'], result[0]['amount_found']) == (25, 4, 0)
    assert result[0]['overlap'] == 20
    assert result[1]['reviews'] == 30
    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(samples)) == 30
        assert db.scalar(select(func.count()).select_from(daily)) == 4
    flipped = refresh(engine, [[dict(r, outcome=1-r['outcome']) for r in batch()]])
    assert flipped[0]['model_found'] == 21 and flipped[0]['amount_found'] == 25


def test_bad_batch_keeps_previous_data():
    engine = create_engine('sqlite://')
    refresh(engine, [batch()])
    with pytest.raises(IntegrityError):
        refresh(engine, [[dict(batch()[0], outcome=4)]])
    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(samples)) == 30
        assert db.scalar(select(func.count()).select_from(daily)) == 4


def test_fixed_budget_and_csv_match():
    data = client.get('/api/model/metrics').json()['review_capacity']
    rows = data['days']
    assert {r['budget'] for r in rows if r['cohort']=='validation'} == {25, 50, 100, 200}
    test = [r for r in rows if r['cohort']=='test']
    assert len(test)==7 and all(r['budget']==r['reviews']==100 for r in test)
    assert {r['day_no'] for r in test}.isdisjoint({r['day_no'] for r in rows if r['cohort']=='validation'})
    response = client.get('/api/ml/review-capacity.csv')
    assert response.status_code==200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert rows == [{k: str(v) for k, v in r.items()} for r in test]
    assert 'upi' not in response.text.lower()
    assert client.get('/api/ml/review-capacity.csv?budget=25').status_code==422
    assert client.get('/api/ml/review-capacity.csv?cohort=validation&budget=25').status_code==200


def test_critical_review_access_and_export():
    txid = str(uuid4())
    with SessionLocal() as db:
        analyst = User(id=str(uuid4()), email=txid+'@example.test', password_hash='unused',
                       role='analyst', display_name='Review analyst')
        db.add(analyst)
        db.add(Transaction(id=txid, amount=15000, sender_upi='sender@demo', recipient_upi='example@demo', typical_amount=100,
                           risk_tier='CRITICAL', risk_score=95, decision='BLOCK', hour=4, review_status='OPEN'))
        db.commit()
        headers = {'Authorization':'Bearer '+access_token(analyst)}
    url = f'/api/cases/{txid}'
    payload = {'status':'UNDER_REVIEW','note':'Review synthetic alert'}
    assert client.patch(url, headers=headers, json=payload).status_code==403
    assert client.patch(url+'/workflow', headers=headers, json=payload).status_code==200
    assert client.get(url+'/audit', headers=headers).json()[-1]['new_status']=='UNDER_REVIEW'

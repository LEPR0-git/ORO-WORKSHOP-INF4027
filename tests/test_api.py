from fastapi.testclient import TestClient
from services.demo_api.app import app

def test_health():
 with TestClient(app) as client:
  r=client.get('/api/v1/health')
  assert r.status_code==200
  assert r.json()['mode']=='SIMULATION'

def test_seed_and_geojson():
 with TestClient(app) as client:
  assert client.post('/api/v1/demo/seed?days=30&n=40').status_code==200
  data=client.get('/api/v1/incidents/geojson').json()
  assert data['type']=='FeatureCollection' and len(data['features'])>=40

def test_training_is_not_fake():
 with TestClient(app) as client:
  data=client.post('/api/v1/admin/training-jobs',json={'model':'mobile-filter'}).json()
  assert data['status']=='MANUAL_COMMAND_REQUIRED'

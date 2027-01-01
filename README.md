# DriverGuard Events API

API REST qui enregistre et restitue les événements de somnolence au volant envoyés par DriverGuard.

## Architecture

- API : FastAPI, SQLAlchemy
- Base de données : PostgreSQL (SQLite pour les tests)
- Observabilité : métriques Prometheus, tableau de bord Grafana, logs JSON, traces OpenTelemetry
- CI/CD : GitHub Actions (tests, Bandit, Trivy, Docker Hub, déploiement sur kind, OWASP ZAP)

## Prérequis

- Git, Python 3.11 ou plus récent, Docker Desktop
- Pour Kubernetes : kind et kubectl

## Installation et tests

```
git clone https://github.com/nourfatnassi352/DriverGuard_event.git
cd DriverGuard_event
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m pytest -q
```

## Lancer avec Docker Compose

Copier `.env.example` en `.env`, remplacer les valeurs, puis :

```
docker compose up --build -d
```

| Service | Adresse |
|---|---|
| API (documentation interactive) | http://localhost:8000/docs |
| Métriques | http://localhost:8000/metrics |
| Prometheus | http://localhost:9091 |
| Grafana | http://localhost:3001 |

Image publiée : `docker pull 1106nour/driverguard-events-api:latest`

## Exemples d'utilisation

| Route | Rôle | Clé API |
|---|---|---|
| `POST /events` | Enregistre 1 à 500 événements | Oui |
| `GET /events?limit=10&driver_id=driver-001` | Liste les événements | Oui |
| `GET /health` | État de l'API et de la base | Non |
| `GET /metrics` | Métriques Prometheus | Non |

```
curl.exe -H "X-API-Key: VOTRE_CLE" -H "Content-Type: application/json" -d "@scripts/sample_events.json" http://localhost:8000/events
curl.exe -H "X-API-Key: VOTRE_CLE" "http://localhost:8000/events?limit=2"
```

Réponse au premier envoi : `{"received":4,"inserted":4,"duplicates":0}`

## Observabilité

- Chaque requête produit une ligne de log JSON avec un `trace_id`.
- Les traces sont affichées dans la console. `TRACING=off` les désactive.
- Le tableau de bord Grafana « DriverGuard Events API » est chargé automatiquement.

## Sécurité

- SAST : Bandit analyse le code. Trivy analyse l'image.
- DAST : OWASP ZAP analyse l'API déployée.
- Les rapports sont des artefacts du workflow GitHub Actions.
- Aucun secret n'est stocké dans le dépôt.

## Déploiement Kubernetes (kind)

```
docker build -t driverguard-events-api:local .
kind create cluster --name driverguard
kind load docker-image driverguard-events-api:local --name driverguard
kubectl create secret generic driverguard-secrets --from-literal=API_KEY=VOTRE_CLE --from-literal=POSTGRES_PASSWORD=VOTRE_MOT_DE_PASSE
kubectl apply -f k8s/
kubectl rollout status deployment/driverguard-api
kubectl port-forward service/driverguard-api 8001:80
```

L'API répond alors sur http://localhost:8001/health.
# DriverGuard Events API

API REST qui enregistre et restitue les événements de somnolence au volant envoyés par DriverGuard.

## Prérequis

- Git
- Python 3.11 ou plus récent
- Docker Desktop

## Lancer avec Docker

1. Copier `.env.example` en `.env` et remplacer les valeurs.
2. Lancer `docker compose up --build -d`.
3. Ouvrir http://localhost:8000/docs.

## Lancer les tests

```
pip install -r requirements-dev.txt
python -m pytest -q
```

## Documentation à venir

CI/CD, observabilité, sécurité et Kubernetes.
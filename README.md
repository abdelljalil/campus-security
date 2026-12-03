# Campus Security IoT

Plateforme distribuée de supervision de sécurité d'un campus (projet Systèmes Répartis et Distribués, 2026).

Les capteurs simulés envoient des événements à une Gateway FastAPI, qui les publie dans RabbitMQ. Le service Detection consomme la file, applique les règles de sécurité, enregistre dans PostgreSQL, et Grafana affiche le tableau de bord.

## Architecture

Simulateur → Gateway (HTTP) → RabbitMQ (AMQP) → Detection → PostgreSQL → Grafana

Détails dans `docs/architecture.md`.

## Prérequis

- Docker et Docker Compose v2
- Python 3.10+ (pour le simulateur et le test de charge)

## Lancement

    docker compose up -d --build

RabbitMQ met environ 20 secondes à démarrer. Pendant ce temps, la Gateway répond 503, ce qui est normal. Vérifier avec :

    curl -i http://localhost:8000/

## Accès

| Interface | URL | Identifiants (dev) |
|---|---|---|
| Gateway (Swagger) | http://localhost:8000/docs | - |
| RabbitMQ | http://localhost:15672 | guest / guest |
| Grafana | http://localhost:3000 | admin / admin |

## Envoyer un événement

    curl -X POST http://localhost:8000/events \
      -H "Content-Type: application/json" \
      -d '{"capteur_id":"fumee-1","type":"fumee","valeur":"oui","salle":"B2"}'

## Règles de détection

- INTRUSION : 3 échecs de badge dans la même salle en moins d'une minute.
- INCENDIE : fumée détectée (valeur positive).

## Tests

Tests fonctionnels, d'intégration et de panne :

    bash tests/smoke_test.sh

Test de charge (nombre de requêtes, requêtes en parallèle) :

    python services/simulator/load_test.py 200 5

## Arrêt

    docker compose down

## Limites connues

- RabbitMQ et PostgreSQL sont des instances uniques (point de défaillance unique).
- Le compteur INTRUSION est en mémoire, non partagé entre plusieurs instances de Detection.
- La Gateway ouvre une connexion RabbitMQ par requête.
- Identifiants en clair, uniquement pour le développement.

## Auteurs

- Étudiant 1 : infrastructure, diagrammes, tests de charge
- Étudiant 2 : simulateur et gateway
- Étudiant 3 : detection, stockage, supervision Grafana

(à compléter avec les noms réels)

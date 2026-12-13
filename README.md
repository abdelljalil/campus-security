# Campus Security IoT

Plateforme distribuée de supervision de sécurité d'un campus (projet Systèmes Répartis et Distribués, 2026).

Les capteurs simulés envoient des événements à une Gateway FastAPI, qui les publie dans RabbitMQ. Le service Detection consomme la file, applique les règles de sécurité, enregistre dans PostgreSQL, et Grafana affiche le tableau de bord.

## Architecture

Simulateur → Gateway (HTTP) → RabbitMQ (AMQP) → Detection → PostgreSQL → Grafana

Détails, diagrammes et choix techniques dans `docs/architecture.md`.

## Prérequis

- Docker et Docker Compose v2
- Python 3.10+ (pour le simulateur, le test de charge et pytest)
- Bibliothèques Python :

      pip install requests pytest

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

Le dashboard est dans Grafana : `Campus Security - Supervision`.

## Envoyer un événement

    curl -X POST http://localhost:8000/events \
      -H "Content-Type: application/json" \
      -d '{"capteur_id":"fumee-1","type":"fumee","valeur":"oui","salle":"B2"}'

## Lancer le simulateur

    python services/simulator/simulator.py

Le simulateur envoie des événements normaux, des scénarios d'attaque badge (règle INTRUSION) et, de temps en temps, une détection de fumée (règle INCENDIE).

## Règles de détection

- INTRUSION : 3 échecs de badge dans la même salle en moins d'une minute.
- INCENDIE : fumée détectée (valeur positive).

## Tests

Tests unitaires des règles (pytest) :

    pytest

Tests fonctionnels, d'intégration et de panne (attention : ce script exécute `docker compose down -v`, donc il efface les données) :

    bash tests/smoke_test.sh

Test de charge (nombre de requêtes, requêtes en parallèle) :

    python services/simulator/load_test.py 200 5

## Arrêt

    docker compose down

## Limites connues

- RabbitMQ et PostgreSQL sont des instances uniques (point de défaillance unique).
- Le compteur INTRUSION est en mémoire, non partagé entre plusieurs instances de Detection.
- La Gateway ouvre une connexion RabbitMQ par requête.
- Si Detection s'arrête, les messages attendent dans la queue mais les alertes sont retardées et le dashboard ne signale pas la panne.
- Identifiants en clair, uniquement pour le développement.

## Auteurs et répartition du travail

Encadrant : Pr. Youssef EL HABOUZ

| Étudiant | Contributions |
|---|---|
| Abdelljalil Ben Mbark | Dépôt GitHub, simulateur, architecture (`docs/architecture.md`), supervision Grafana, présentation, script `tests/smoke_test.sh` |
| Kaoutar Amehmaze | Gateway (FastAPI), test de charge (`load_test.py`), pytest |
| Hiba Bahaki | Service Detection, tests des règles (`tests/test_rules.py`), rapport |
## Rapport et présentation
- Rapport : docs/rapport.pdf
- Présentation : docs/Campus Security IoT.pdf

## Rapport et présentation
- Rapport : docs/rapport.pdf
- Présentation : docs/Campus_Security_IoT.pdf

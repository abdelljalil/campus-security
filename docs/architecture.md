# Architecture - Campus Security IoT

## Vue d'ensemble

```
Simulateur -> Gateway (FastAPI) -> RabbitMQ (sensor.events) -> Detection -> PostgreSQL -> Grafana
```

1. Le simulateur envoie un `POST /events` (HTTP, port 8000) à la Gateway.
2. La Gateway valide le JSON avec Pydantic, ajoute un `timestamp`, puis publie le message sur l'exchange `campus.exchange` (routing key `sensor.event`) avec `delivery_mode=2` (message persistant).
3. RabbitMQ route le message vers la queue durable `sensor.events`.
4. Detection consomme la queue, enregistre l'événement dans la table `events`, applique les règles de sécurité, écrit les alertes dans `alerts`, puis envoie l'ack.
5. Grafana lit PostgreSQL et affiche le dashboard `Campus Security - Supervision`.

## Format d'un événement

Envoyé par le simulateur :

```json
{"capteur_id": "badge-1", "type": "badge", "valeur": "echec", "salle": "A1"}
```

Reçu par Detection (la Gateway ajoute le `timestamp`) :

```json
{"capteur_id": "badge-1", "type": "badge", "valeur": "echec", "salle": "A1", "timestamp": "2026-12-03T16:25:00.000000"}
```

| Champ | Description |
|---|---|
| `capteur_id` | identifiant du capteur (ex: `porte-1`, `fumee-1`) |
| `type` | `porte`, `mouvement`, `badge`, `fumee`, `temperature` (autre valeur : HTTP 422) |
| `valeur` | texte libre, interprété par Detection (voir ci-dessous) |
| `salle` | salle concernée (ex: `A1`, `B2`, `C3`) |
| `timestamp` | ajouté par la Gateway à la publication (heure locale ISO) |

### Valeurs utilisées par le simulateur

| Type | Valeurs | Remarque |
|---|---|---|
| `porte` | `ouverte`, `fermee` | |
| `mouvement` | `detecte`, `aucun` | |
| `badge` | `succes`, `echec` | seul `echec` alimente la règle INTRUSION |
| `fumee` | `non` (normal), `oui` / `detectee` | seul un état positif déclenche INCENDIE |
| `temperature` | nombre en texte (ex: `"22"`) | |

## Règles de détection

- **INTRUSION** : 3 échecs de badge (`badge` + `echec`) dans la même salle en moins d'une minute. Le compteur est gardé en mémoire dans le processus Detection, et il est remis à zéro après chaque alerte.
- **INCENDIE** : un événement `fumee` avec une valeur positive (`oui`, `detecte`, `detectee`, `yes`, `true`, `1`) crée une alerte immédiatement.

## Stockage PostgreSQL

Base `campus`, créée automatiquement par Detection au démarrage.

```sql
events (id SERIAL PK, type VARCHAR(50), salle VARCHAR(50), valeur TEXT, timestamp TIMESTAMPTZ)
alerts (id SERIAL PK, type VARCHAR(50), salle VARCHAR(50), message TEXT, timestamp TIMESTAMPTZ)
```

La colonne `events.valeur` contient le JSON complet de l'événement.

## Communication et ports

| Service | Port | Protocole | Accès |
|---|---|---|---|
| Gateway | 8000 | HTTP REST | `POST /events`, `GET /` |
| RabbitMQ | 5672 | AMQP | queue `sensor.events` (user `guest`) |
| RabbitMQ UI | 15672 | HTTP | http://localhost:15672 (`guest` / `guest`) |
| PostgreSQL | 5432 | SQL | base `campus`, user `campus` |
| Grafana | 3000 | HTTP | http://localhost:3000 (`admin` / `admin`) |

Les mots de passe sont des valeurs de développement uniquement.

## Gestion des pannes

| Panne | Comportement actuel | Solution envisagée |
|---|---|---|
| RabbitMQ arrêté | La Gateway répond 503 ; le client doit réessayer | Cluster RabbitMQ avec quorum queues |
| PostgreSQL arrêté | Detection remet le message dans la queue (`requeue=True`) et attend la reconnexion | Réplica PostgreSQL et sauvegardes régulières |
| Detection arrêté | Les messages restent dans la queue durable `sensor.events` | Plusieurs instances consommatrices (competing consumers) |
| Gateway arrêtée | Le simulateur reçoit une erreur de connexion, l'événement est perdu | Plusieurs instances derrière un load balancer, réessai côté client |
| Message invalide | Rejeté sans remise en queue (`requeue=False`), pas de boucle infinie | Dead-letter queue pour analyse |

## Garanties et limites connues

- **Livraison "au moins une fois"** : un message est acquitté après l'écriture en base. Si une erreur survient après le commit, il peut être traité deux fois, donc un événement peut apparaître en double.
- **Compteur INTRUSION en mémoire** : avec plusieurs instances de Detection, chacune compte séparément et l'alerte peut être manquée. Il faudrait un stockage partagé (ex: Redis).
- **Connexion RabbitMQ par requête** : la Gateway ouvre et ferme une connexion à chaque `POST`, ce qui limite le débit. Une connexion partagée est une amélioration possible.
- **Single point of failure** : une seule instance de RabbitMQ et de PostgreSQL.
- **Sécurité** : identifiants en clair dans `docker-compose.yml`, acceptables uniquement en développement.

## Répartition du travail

- Étudiant 1 : infrastructure (Docker Compose, RabbitMQ), diagrammes, tests de charge
- Étudiant 2 : simulateur + gateway
- Étudiant 3 : detection (règles) + stockage + supervision Grafana

*(à mettre à jour avec les noms réels avant la remise)*

## Tests et évaluation

### Tests fonctionnels et d'intégration

Le script `tests/smoke_test.sh` couvre : validation des événements (200/422), persistance des messages pendant l'arrêt de Detection, panne de RabbitMQ (503 puis reprise), fonctionnement du simulateur, règles INTRUSION et INCENDIE, et stockage PostgreSQL.

### Test de charge

Mesures réalisées avec `services/simulator/load_test.py` (requêtes POST `/events` sur un environnement Docker Compose local) :

| Requêtes | Workers | Succès | Débit (req/s) | Latence moyenne | p95 | Max |
|---|---|---|---|---|---|---|
| 200 | 5 | 200/200 | 63.3 | 78.5 ms | 90.3 ms | 101.2 ms |
| 500 | 10 | 500/500 | 58.9 | 168.9 ms | 202.1 ms | 252.6 ms |
| 1000 | 20 | 1000/1000 | 56.6 | 351.9 ms | 459.3 ms | 550.1 ms |

### Interprétation

Le taux de réussite reste à 100 % sous charge. En revanche, le débit stagne autour de 60 req/s et la latence augmente presque linéairement avec le nombre de requêtes concurrentes. Le goulot d'étranglement est la création d'une connexion RabbitMQ par requête dans la Gateway (`get_channel()`). Une connexion partagée, ou un pool de connexions, devrait améliorer ces résultats.

# Campus Security IoT

Plateforme distribuee de supervision de securite d'un campus (projet Systemes Repartis et Distribues, 2026).

## Lancer l'infrastructure

```bash
docker compose up -d
```

- RabbitMQ (interface web) : http://localhost:15672 (guest / guest)
- PostgreSQL : localhost:5432 (base `campus`, user `campus`)

## Arreter

```bash
docker compose down
```

## Documentation

Voir `docs/architecture.md` (format des evenements, queue, connexions).

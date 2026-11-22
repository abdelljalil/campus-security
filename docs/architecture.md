# Architecture

Simulateur -> Gateway -> RabbitMQ -> Detection -> PostgreSQL -> API

## Format d'un evenement (JSON)

{
  "sensor_id": "door-1",
  "type": "door_open",
  "zone": "B2",
  "value": 1,
  "timestamp": "2026-11-22T21:00:00Z"
}

## Types d'evenements

door_open, motion, badge_ok, badge_fail, smoke, temperature

## RabbitMQ

- Queue: sensor.events
- Host: localhost, port 5672
- User: guest, password: guest
- Interface web: http://localhost:15672

## PostgreSQL

- Host: localhost, port 5432
- Base: campus, user: campus, password: secret

## Qui fait quoi

- Etudiant 1: infrastructure (Docker Compose, RabbitMQ), diagrammes, tests de charge
- Etudiant 2: simulateur + gateway
- Etudiant 3: detection (2 regles) + stockage + affichage des alertes
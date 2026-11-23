import json
import os
from datetime import datetime
from typing import Literal

import pika
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Gateway - Campus Security")

# Configuration (RABBIT_HOST = "rabbitmq" quand on sera dans Docker)
RABBIT_HOST = os.getenv("RABBIT_HOST", "localhost")
EXCHANGE = "campus.exchange"
QUEUE = "sensor.events"
ROUTING_KEY = "sensor.event"


# 1. Modele de l'event
class Event(BaseModel):
    capteur_id: str
    type: Literal["porte", "mouvement", "badge", "fumee", "temperature"]
    valeur: str   # porte: ouverte/fermee | mouvement: detecte | badge: ok/echec | fumee: detectee
    salle: str


# 2. Connexion a RabbitMQ (exchange + queue + binding)
def get_channel():
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            RABBIT_HOST, 5672, "/", pika.PlainCredentials("guest", "guest")
        )
    )
    channel = connection.channel()
    channel.exchange_declare(exchange=EXCHANGE, exchange_type="direct", durable=True)
    channel.queue_declare(queue=QUEUE, durable=True)
    channel.queue_bind(queue=QUEUE, exchange=EXCHANGE, routing_key=ROUTING_KEY)
    return connection, channel


# 3. Route principale: reception des events
@app.post("/events")
def recevoir_event(event: Event):
    data = event.model_dump()
    data["timestamp"] = datetime.now().isoformat()

    try:
        connection, channel = get_channel()
        channel.basic_publish(
            exchange=EXCHANGE,
            routing_key=ROUTING_KEY,
            body=json.dumps(data),
            properties=pika.BasicProperties(
                delivery_mode=2,  # message persistant
                content_type="application/json",
            ),
        )
        connection.close()
    except (pika.exceptions.AMQPError, OSError):
        raise HTTPException(status_code=503, detail="RabbitMQ indisponible")

    return {"status": "ok", "message": "Event envoye a RabbitMQ", "event": data}


# 4. Route de test
@app.get("/")
def home():
    return {"status": "Gateway en ligne"}
import json
import os
import threading
from datetime import datetime
from typing import Literal

import pika
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Gateway - Campus Security")

RABBIT_HOST = os.getenv("RABBIT_HOST", "localhost")
EXCHANGE = "campus.exchange"
QUEUE = "sensor.events"
ROUTING_KEY = "sensor.event"


class Event(BaseModel):
    capteur_id: str
    type: Literal["porte", "mouvement", "badge", "fumee", "temperature"]
    valeur: str
    salle: str


# Connection partagee (une seule, reutilisee) protegee par un verrou
_lock = threading.Lock()
_connection = None
_channel = None


def _connecter():
    global _connection, _channel
    _connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            RABBIT_HOST, 5672, "/", pika.PlainCredentials("guest", "guest"),
            heartbeat=60,
        )
    )
    _channel = _connection.channel()
    _channel.exchange_declare(exchange=EXCHANGE, exchange_type="direct", durable=True)
    _channel.queue_declare(queue=QUEUE, durable=True)
    _channel.queue_bind(queue=QUEUE, exchange=EXCHANGE, routing_key=ROUTING_KEY)


def _publier(body: str):
    global _connection, _channel
    if _connection is None or _connection.is_closed or _channel.is_closed:
        _connecter()
    _channel.basic_publish(
        exchange=EXCHANGE,
        routing_key=ROUTING_KEY,
        body=body,
        properties=pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
        ),
    )


@app.post("/events")
def recevoir_event(event: Event):
    data = event.model_dump()
    data["timestamp"] = datetime.now().isoformat()
    body = json.dumps(data)

    with _lock:
        try:
            _publier(body)
        except pika.exceptions.AMQPError:
            # connection cassee: on reconnecte et on reessaie une fois
            try:
                _connecter()
                _publier(body)
            except pika.exceptions.AMQPError:
                raise HTTPException(status_code=503, detail="RabbitMQ indisponible")

    return {"status": "ok", "message": "Event envoye a RabbitMQ", "event": data}


@app.get("/")
def home():
    return {"status": "Gateway en ligne"}

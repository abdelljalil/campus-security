import pika, json, os, time, psycopg2
from datetime import datetime, timedelta
from collections import defaultdict

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
POSTGRES_DSN = os.getenv("DATABASE_URL", "postgresql://user:password@postgres:5432/campus")

# Memoire pour regle 1: salle -> liste des timestamps echec
echecs = defaultdict(list)

def get_db():
    while True:
        try:
            return psycopg2.connect(POSTGRES_DSN)
        except Exception as e:
            print(f"Postgres pas pret, retry... {e}")
            time.sleep(2)

def init_db(conn):
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id SERIAL PRIMARY KEY,
            type VARCHAR(50), salle VARCHAR(50),
            valeur TEXT, timestamp TIMESTAMPTZ DEFAULT NOW()
        );
        CREATE TABLE IF NOT EXISTS alerts (
            id SERIAL PRIMARY KEY,
            type VARCHAR(50), salle VARCHAR(50),
            message TEXT, timestamp TIMESTAMPTZ DEFAULT NOW()
        );
    """)
    conn.commit()

def save_event(conn, event):
    cur = conn.cursor()
    cur.execute("INSERT INTO events (type, salle, valeur) VALUES (%s,%s,%s)",
                (event.get("type"), event.get("salle"), json.dumps(event)))
    conn.commit()

def save_alert(conn, type_alerte, salle, msg):
    cur = conn.cursor()
    cur.execute("INSERT INTO alerts (type, salle, message) VALUES (%s,%s,%s)",
                (type_alerte, salle, msg))
    conn.commit()
    print(f"🚨 ALERTE: {type_alerte} - {salle} - {msg}")

def check_rules(conn, event):
    salle = event.get("salle")
    typ = event.get("type")
    valeur = str(event.get("valeur", "")).lower()
    now = datetime.now()

    # Regle 2: Fumee - ghir ila vraiment detectee
    if typ == "fumee" and valeur in ["oui", "detecte", "detectee", "yes", "true", "1"]:
        save_alert(conn, "INCENDIE", salle, "Fumee detectee")
        return

    # Regle 1: 3 echecs badge en 1 min - valeur machi statut
    if typ == "badge" and valeur == "echec":
        echecs[salle].append(now)
        echecs[salle] = [t for t in echecs[salle] if now - t < timedelta(minutes=1)]
        if len(echecs[salle]) >= 3:
            save_alert(conn, "INTRUSION", salle, "3 echecs badge en 1 min")
            echecs[salle].clear()

def main():
    conn = get_db()
    init_db(conn)
    print("Detection pret, en attente...")

    while True:
        try:
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(host=RABBITMQ_HOST))
            channel = connection.channel()
            channel.queue_declare(queue="sensor.events", durable=True)

            def callback(ch, method, props, body):
                nonlocal conn
                try:
                    event = json.loads(body)
                except ValueError as e:
                    print(f"Message invalide, rejete: {e}")
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
                    return
                try:
                    print(f"Recu: {event}")
                    save_event(conn, event)
                    check_rules(conn, event)
                    # ack seulement apres l'ecriture en base
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                except psycopg2.Error as e:
                    # PostgreSQL indisponible: on remet le message dans la queue
                    # et on se reconnecte (get_db attend que Postgres revienne)
                    print(f"Erreur PostgreSQL, message remis dans la queue: {e}")
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                    try:
                        conn.close()
                    except Exception:
                        pass
                    conn = get_db()
                except Exception as e:
                    print(f"Erreur: {e}")
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

            channel.basic_consume(queue="sensor.events", on_message_callback=callback)
            channel.start_consuming()
        except Exception as e:
            print(f"RabbitMQ pas pret, retry... {e}")
            time.sleep(3)

if __name__ == "__main__":
    main()
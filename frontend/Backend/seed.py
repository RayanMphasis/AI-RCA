import sqlite3

conn = sqlite3.connect("ai_rca.db")

cursor = conn.cursor()

cursor.execute("""
INSERT INTO logs(timestamp, level, service, message)
VALUES
('10:41','ERROR','Payment Service','Database timeout'),
('10:40','WARNING','Order Service','High memory usage'),
('10:38','ERROR','User Service','503 Service Unavailable')
""")

conn.commit()
conn.close()

print("Data inserted")
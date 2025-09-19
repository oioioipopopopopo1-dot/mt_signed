import mysql.connector
import json

conn = mysql.connector.connect(
        host='192.168.80.202',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
)
cursor = conn.cursor(dictionary=True)

# Exemplo: para todos os pares máquina-campanha já existentes
cursor.execute("SELECT id, machine_token, campaign_id FROM campaign_updates")
updates = cursor.fetchall()

for update in updates:
    campaign_id = update['campaign_id']
    # Buscar todas as mídias da campanha
    cursor.execute("""
        SELECT m.filename
        FROM campaign_media cm
        JOIN media m ON cm.media_id = m.id
        WHERE cm.campaign_id = %s
    """, (campaign_id,))
    files = [row['filename'] for row in cursor.fetchall()]
    files_json = json.dumps(files, ensure_ascii=False)
    # Atualizar o campo files
    cursor.execute(
        "UPDATE campaign_updates SET files=%s WHERE id=%s",
        (files_json, update['id'])
    )

conn.commit()
cursor.close()
conn.close()
print("Campo 'files' atualizado corretamente para todos os pares máquina-campanha.")
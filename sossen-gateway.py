#!/usr/bin/env python3
import argparse
import tinytuya
import base64
import re
import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
import json
import time
import sys
import os

# Configuration des arguments de ligne de commande
parser = argparse.ArgumentParser(description="Passerelle Tuya MQTT pour Micro-Onduleur Sossen")
parser.add_argument("--server", action="store_true", help="Mode serveur : masque les sorties régulières pour ne garder que les erreurs.")
parser.add_argument("--debug", action="store_true", help="Mode debug : affiche les trames brutes et informations de débogage.")
args = parser.parse_args()

def log_info(msg):
    if not args.server or args.debug:
        print(msg)

def log_debug(msg):
    if args.debug:
        print(msg)

def log_error(msg):
    print(msg, file=sys.stderr)

# Chargement de la configuration externe
CONFIG_FILE = os.path.join(os.path.dirname(__file__), 'config.json')
if not os.path.exists(CONFIG_FILE):
    log_error(f"❌ Fichier de configuration manquant : {CONFIG_FILE}")
    sys.exit(1)

with open(CONFIG_FILE, 'r') as f:
    config = json.load(f)

# Assignation des variables
DEVICE_ID = config['DEVICE_ID']
IP_ONDULEUR = config['IP_ONDULEUR']
LOCAL_KEY = config['LOCAL_KEY']
MQTT_BROKER = config['MQTT_BROKER']
MQTT_PORT = config['MQTT_PORT']
MQTT_USER = config.get('MQTT_USER', '')
MQTT_PASS = config.get('MQTT_PASS', '')
TOPIC_BASE = config['TOPIC_BASE']

# ==============================================================================
# FONCTIONS UTILITAIRES
# ==============================================================================
def extraire_registre(hex_str, code_registre):
    pattern = r"01011[01]" + re.escape(code_registre) + r"([0-9a-fA-F]{4})"
    match = re.search(pattern, hex_str)
    return int(match.group(1), 16) if match else 0

def extraire_registre_32bit(hex_str, reg_poids_fort, reg_poids_faible):
    high = extraire_registre(hex_str, reg_poids_fort)
    low = extraire_registre(hex_str, reg_poids_faible)
    return (high << 16) + low

# ==============================================================================
# INITIALISATION MQTT
# ==============================================================================
client = mqtt.Client(callback_api_version=CallbackAPIVersion.VERSION2)
if MQTT_USER and MQTT_PASS:
    client.username_pw_set(MQTT_USER, MQTT_PASS)

client.will_set(f"{TOPIC_BASE}/LWT", payload="Offline", qos=1, retain=True)

try:
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.loop_start()
    client.publish(f"{TOPIC_BASE}/LWT", payload="Online", qos=1, retain=True)
except Exception as e:
    log_error(f"❌ Erreur MQTT : {e}")
    sys.exit(1)

d = tinytuya.Device(DEVICE_ID, IP_ONDULEUR, LOCAL_KEY)
d.set_version(3.5)
d.set_socketTimeout(30)

log_info("🚀 Passerelle Sossen en mode Multi-Topic active. Découverte automatique jMQTT parée.")
log_debug(f"🔍 Mode debug activé. Connexion à {IP_ONDULEUR} (Device: {DEVICE_ID})")

# ==============================================================================
# BOUCLE D'ENVOI ÉCLATÉE
# ==============================================================================
try:
    while True:
        try:
            data = d.receive()
            if data and 'dps' in data and '21' in data['dps']:
                try:
                    hex_str = base64.b64decode(data['dps']['21']).hex()
                    log_debug(f"🔍 Trame brute décodée : {hex_str}")

                    # Extraction des grandeurs physiques
                    v_ac = round(extraire_registre(hex_str, '52') * 0.1161, 1)
                    freq_ac = round(extraire_registre(hex_str, '02') * 0.006077, 2)
                    w_ac = extraire_registre_32bit(hex_str, '26', '27')
                    i_ac = round(w_ac / v_ac, 2) if v_ac > 0 else 0.0
                    temp = extraire_registre(hex_str, '57') / 10.0

                    v_pvs = [extraire_registre(hex_str, r) / 10.0 for r in ['32', '36', '3a', '3e']]
                    a_pvs = [extraire_registre(hex_str, r) / 100.0 for r in ['33', '37', '3b', '3f']]
                    w_pvs = [extraire_registre_32bit(hex_str, h, l) for h, l in [('30','31'), ('34','35'), ('38','39'), ('3c','3d')]]
                    w_dc_total = sum(w_pvs)

                    # Dictionnaire plat pour publication par sous-topics
                    data_points = {
                        "Temperature": temp,
                        "Grid_Voltage": v_ac,
                        "Grid_Frequency": freq_ac,
                        "Grid_Power": w_ac,
                        "Grid_Current": i_ac,
                        "Total_DC_Power": w_dc_total,
                        "PV1_Voltage": v_pvs[0], "PV1_Current": a_pvs[0], "PV1_Power": w_pvs[0],
                        "PV2_Voltage": v_pvs[1], "PV2_Current": a_pvs[1], "PV2_Power": w_pvs[1],
                        "PV3_Voltage": v_pvs[2], "PV3_Current": a_pvs[2], "PV3_Power": w_pvs[2],
                        "PV4_Voltage": v_pvs[3], "PV4_Current": a_pvs[3], "PV4_Power": w_pvs[3]
                    }

                    # Envoi d'un message MQTT par point de donnée
                    for topic_suffix, value in data_points.items():
                        client.publish(f"{TOPIC_BASE}/{topic_suffix}", payload=str(value), qos=1, retain=False)

                    log_info(f"📡 [Multi-Topic] {len(data_points)} variables poussées vers MQTT.")

                except Exception as parse_err:
                    log_error(f"⚠️ Erreur parsing : {parse_err}")

        except Exception as comm_err:
            log_error(f"⚠️ Erreur de communication avec l'onduleur : {comm_err}")
            time.sleep(5)

        time.sleep(0.1)

except KeyboardInterrupt:
    log_info("\nArrêt.")
finally:
    client.publish(f"{TOPIC_BASE}/LWT", payload="Offline", qos=1, retain=True)
    client.loop_stop()
    client.disconnect()


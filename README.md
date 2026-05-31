# Sossen-2400 Tuya to MQTT Gateway

Cette passerelle locale en Python permet de récupérer les données de production photovoltaïque (PV) d'un micro-onduleur **Sossen** (ex: Sossen-2400) fonctionnant sous le protocole **Tuya (version 3.5)**.

L'onduleur ne renvoyant pas directement des valeurs claires mais une trame brute encodée (en Base64 sous le Dps `21`), ce script se charge de se connecter localement à l'appareil, de décoder les registres hexadécimaux, et de publier chaque grandeur physique vers votre broker **MQTT** (idéal pour l'intégrer dans Home Assistant, Jeedom avec jMQTT, etc.).

## 🌟 Fonctionnalités

- **Communication locale (Local API)** : Indépendant du cloud Tuya après récupération des identifiants.
- **Décodage des trames brutes** : Extraction de la tension, courant, fréquence, et puissance AC/DC (incluant le détail des 4 entrées PV).
- **Multi-Topic MQTT** : Chaque valeur est publiée sur un sous-topic distinct pour faciliter son intégration.
- **Fiabilité** : Gestion des erreurs réseau, reconnexions automatiques et suivi du statut via un topic Last Will and Testament (LWT).
- **Prêt pour la production** : Fichier `systemd` inclus pour fonctionner en tant que service en arrière-plan.

---

## 📋 Prérequis

1. Un système sous Linux (ex: Raspberry Pi, Debian, Ubuntu).
2. **Python 3** et `pip` installés.
3. Un **Broker MQTT** (comme Mosquitto) fonctionnel.
4. Les informations Tuya de votre onduleur :
   - `DEVICE_ID` (ID de l'appareil)
   - `IP_ONDULEUR` (Adresse IP fixe recommandée)
   - `LOCAL_KEY` (Clé locale Tuya, à récupérer via la plateforme développeur Tuya ou des outils comme `tinytuya`)

---

## 🛠️ Installation

Nous recommandons d'installer la passerelle dans `/opt/sossen-tuya-mqtt` (chemin utilisé par défaut dans le fichier service).

```bash
# Cloner le dépôt
sudo git clone https://github.com/farwarx/sossen-tuya-mqtt.git /opt/sossen-tuya-mqtt
cd /opt/sossen-tuya-mqtt

# Installer les dépendances (tinytuya et paho-mqtt)
sudo pip3 install -r requirements.txt
```

---

## ⚙️ Configuration

1. Copiez le fichier d'exemple de configuration :
   ```bash
   sudo cp config.json.example config.json
   ```

2. Éditez le fichier `config.json` avec vos propres valeurs :
   ```bash
   sudo nano config.json
   ```
   *Note : Le paramètre `TOPIC_BASE` détermine la racine des messages MQTT (ex: `sossen/onduleur`).*

---

## 🚀 Utilisation

### Test manuel

Avant de lancer le script en arrière-plan, vérifiez que tout fonctionne correctement en le lançant manuellement :

```bash
python3 sossen-gateway.py
```

Vous pouvez également utiliser des options de lancement :
- `--server` : Masque les affichages standards (recommandé pour une utilisation en service), seules les erreurs s'afficheront.
- `--debug` : Affiche les informations de débogage, y compris les trames brutes décodées de l'onduleur. (Ex: `python3 sossen-gateway.py --debug`)

Vous devriez voir les messages vous indiquant que les variables sont poussées vers MQTT. Utilisez un outil comme [MQTT Explorer](http://mqtt-explorer.com/) pour observer les données arriver.

### Lancement en tant que service (Systemd)

Le fichier service fourni inclut par défaut l'option `--server` pour éviter d'inonder le journal du système avec les affichages réguliers. Pour que la passerelle démarre automatiquement au boot du système et tourne en tâche de fond :

1. Lier le fichier de service à systemd :
   ```bash
   sudo ln -s /opt/sossen-tuya-mqtt/sossen-gateway.service /etc/systemd/system/sossen-gateway.service
   ```
   *(Ou copiez-le si vous préférez : `sudo cp sossen-gateway.service /etc/systemd/system/`)*

2. Recharger le démon systemd :
   ```bash
   sudo systemctl daemon-reload
   ```

3. Activer le démarrage automatique et lancer le service :
   ```bash
   sudo systemctl enable sossen-gateway.service
   sudo systemctl start sossen-gateway.service
   ```

4. Vérifier les logs en cas de problème :
   ```bash
   sudo journalctl -u sossen-gateway.service -f
   ```

---

## 📊 Données MQTT (Topics)

Si votre `TOPIC_BASE` est configuré sur `sossen/onduleur`, voici les topics publiés :

- **Statut de la passerelle**
  - `sossen/onduleur/LWT` : `Online` ou `Offline`
- **Réseau (AC)**
  - `sossen/onduleur/Grid_Voltage` (V)
  - `sossen/onduleur/Grid_Frequency` (Hz)
  - `sossen/onduleur/Grid_Power` (W)
  - `sossen/onduleur/Grid_Current` (A)
- **Onduleur / DC**
  - `sossen/onduleur/Temperature` (°C)
  - `sossen/onduleur/Total_DC_Power` (W)
- **Panneaux Solaires (PV1 à PV4)**
  - `sossen/onduleur/PV1_Voltage` (V)
  - `sossen/onduleur/PV1_Current` (A)
  - `sossen/onduleur/PV1_Power` (W)
  *(Idem pour PV2, PV3, PV4)*

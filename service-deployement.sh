#!/bin/bash

# Si un argument est passé, on l'utilise comme nom de VM/service
if [ -n "$1" ]; then
  VM_NAME="$1"
else
  VM_NAME=$(hostname)
fi

# Mapping des VMs vers leurs services
declare -A services=(
  ["Service_Add"]="http://homepages.laas.fr/smedjiah/tmp/SumService.js"
  ["Service_Sub"]="http://homepages.laas.fr/smedjiah/tmp/SubService.js"
  ["Service_Mul"]="http://homepages.laas.fr/smedjiah/tmp/MulService.js"
  ["Service_Div"]="http://homepages.laas.fr/smedjiah/tmp/DivService.js"
  ["Service_Calc"]="http://homepages.laas.fr/smedjiah/tmp/CalculatorService.js"
)

SERVICE_URL=${services[$VM_NAME]}

if [ -z "$SERVICE_URL" ]; then
  echo "Aucun service défini pour la VM '$VM_NAME'. Arrêt du script."
  exit 1
fi

echo "Nom de la VM/service : $VM_NAME"
echo "Service à installer : $SERVICE_URL"

# Installer les dépendances
sudo apt-get update -y
sudo apt-get install -y nodejs npm curl

# Installer une version récente de Node.js si nécessaire
if ! node -v | grep -q 'v1[0-9]\.'; then
  echo "Installation de Node.js version 18.x..."
  curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

# Installer sync-request
sudo npm install -g sync-request

# Préparer le dossier du service
mkdir -p ~/node_service
cd ~/node_service

# Télécharger le bon service
echo "Téléchargement de $SERVICE_URL..."
wget -q -O service.js "$SERVICE_URL"

# Lancer le service
echo "Démarrage du service Node.js..."
nohup node service.js > service.log 2>&1 &
echo "Service '$VM_NAME' lancé avec succès."

#!/bin/bash
# ═══════════════════════════════════════════════════════════════════
#  DÉMARRAGE UNIFIÉ DE LA PILE ROBOTIQUE AMR 4.0 (Projet Individuel)
#  Lance l'ensemble du système via le launch file unique raia_all.launch.py :
#    - Gazebo Classic (Atelier CMS factory_workshop.world)
#    - Robot AMR (Cinématique différentielle + capteurs)
#    - Nav2 (Localisation AMCL, Planification globale/locale, Costmaps)
#    - Multiplexeur de commande sécurisé (cmd_vel_mux : E-STOP > Manuel > Auto)
#    - Gestionnaire d'états (raia_state_manager : Auto / Manuel / E-STOP)
#    - Narrateur vocal de mission (mission_narrator : FR/EN sans chevauchement)
#    - Interface Web 2.0 & flux vidéo caméra (web_server : Port 8080)
#    - Animateur piéton d'atelier (worker_patrol)
#    - Séquenceur de mission automatique (run_mission)
#
#  Usage : bash start_unified_stack.sh
# ═══════════════════════════════════════════════════════════════════

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║      AMR 4.0 — DÉMARRAGE DE LA PILE UNIFIÉE (Projet Individuel)    ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════════╝${NC}"

# 1. Nettoyage préventif
echo -e "\n${YELLOW}[1/4] Nettoyage des processus antérieurs...${NC}"
pkill -9 -f 'controller_server|planner_server|behavior_server|bt_navigator|lifecycle_manager|map_server|amcl|smoother_server|velocity_smoother|waypoint_follower|gzserver|gzclient|robot_state_publisher|rviz2|raia_state_manager|cmd_vel_mux|mission_narrator|web_server' 2>/dev/null || true
killall -9 gzserver gzclient robot_state_publisher component_container_isolated component_container rviz2 python3 2>/dev/null || true
rm -f /dev/shm/fastrtps_* /dev/shm/sem.fastrtps_* 2>/dev/null || true
sleep 1
echo -e "${GREEN}    ✓ Environnement nettoyé et prêt.${NC}"

# 2. Variables d'environnement WSLg & ROS 2
export MESA_D3D12_DEFAULT_ADAPTER_NAME=Intel
export GAZEBO_MODEL_DATABASE_URI=""
export FASTRTPS_DEFAULT_PROFILES_FILE=$HOME/fastdds_udp_only.xml
source /opt/ros/humble/setup.bash
cd ~/ros2_ws
colcon build --symlink-install --packages-select raia_amr_description > /dev/null 2>&1 || true
source ~/ros2_ws/install/setup.bash
cd ~/ros2_ws/src/raia_amr_description

# 3. Application des obstacles fixes et zones interdites (Keep-Out)
echo -e "\n${YELLOW}[2/4] Vérification des obstacles fixes et champs interdits...${NC}"
python3 ~/ros2_ws/src/raia_amr_description/apply_fixed_obstacles_and_keepout.py

# 4. Lancement unifié ROS 2
echo -e "\n${YELLOW}[3/4] Démarrage du système unifié via raia_all.launch.py...${NC}"
ROBOT_IP=$(hostname -I | awk '{print $1}')
echo -e "${GREEN}    ✓ Tableau de bord Web : http://localhost:8080 ou http://${ROBOT_IP}:8080${NC}"
echo -e "${GREEN}    ✓ Commandes : Clavier (ZQSD / Flèches), D-Pad virtuel, E-STOP${NC}"
echo -e "${YELLOW}    Lancement en cours... (Appuyez sur Ctrl+C pour quitter)${NC}\n"

ros2 launch raia_amr_description raia_all.launch.py gui:=true use_rviz:=false auto_mission:=true narrator:=true narrator_lang:=fr

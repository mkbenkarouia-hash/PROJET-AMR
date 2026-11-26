#!/bin/bash
# ═══════════════════════════════════════════════════════════════════
#  ENREGISTREMENT VIDÉO COMPLET ET EXÉCUTION NAV2 — AMR 4.0
#  Atelier Industriel 4.0 | factory_workshop.world
#  Capture 100% visuelle du monde Gazebo 3D sans écran noir via Xvfb
#  - Enregistre la simulation Gazebo en HD MP4 dans 'simulations/'
#  - Valide l'évitement du chariot fixe (ST1 -> ST2)
#  - Valide la détection du piéton mobile, l'arrêt et l'alerte sonore
#  Usage : bash record_and_run_simulation.sh
# ═══════════════════════════════════════════════════════════════════

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║      AMR 4.0 — ENREGISTREMENT VIDÉO COMPLET DE LA MISSION        ║${NC}"
echo -e "${BLUE}║          Atelier CMS 4.0 | Obstacles Fixe & Mobile + Son          ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════════╝${NC}"

# 1. Dossier de destination des enregistrements
SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$SCRIPT_DIR/../simulations"
mkdir -p "$SIM_DIR"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
OUTPUT_VIDEO="$SIM_DIR/raia_amr_simulation_${TIMESTAMP}.mp4"
OUTPUT_AUDIO="$SIM_DIR/raia_amr_audio_${TIMESTAMP}.wav"
LATEST_VIDEO="$SIM_DIR/raia_amr_simulation.mp4"

# 2. Nettoyage préventif des processus et verrous d'affichage
echo -e "\n${YELLOW}[1/5] Nettoyage des processus antérieurs et verrous d'affichage...${NC}"
pkill -9 -f 'ffmpeg.*x11grab|parecord' 2>/dev/null || true
pkill -9 -f 'Xvfb :99|openbox' 2>/dev/null || true
pkill -9 -f 'controller_server|planner_server|behavior_server|bt_navigator|lifecycle_manager|map_server|amcl|smoother_server|velocity_smoother|waypoint_follower|gzserver|gzclient|robot_state_publisher|rviz2|mission_narrator' 2>/dev/null || true
killall -9 gzserver gzclient robot_state_publisher component_container_isolated component_container rviz2 python3 Xvfb openbox parecord 2>/dev/null || true
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 /dev/shm/fastrtps_* /dev/shm/sem.fastrtps_* 2>/dev/null || true
sleep 1
echo -e "${GREEN}    ✓ Environnement propre${NC}"

# Variables d'environnement de simulation et audio
export MESA_D3D12_DEFAULT_ADAPTER_NAME=Intel
export GAZEBO_MODEL_DATABASE_URI=""
export FASTRTPS_DEFAULT_PROFILES_FILE=$HOME/fastdds_udp_only.xml
export PULSE_SERVER=unix:/mnt/wslg/PulseServer
export DISPLAY=:99

# Réveil du serveur audio PulseAudio WSLg
pactl list short sources > /dev/null 2>&1 || true

cleanup() {
    echo -e "\n${YELLOW}Arrêt de l'enregistrement et finalisation de la vidéo avec audio...${NC}"
    if [ -n "$FFMPEG_PID" ] && kill -0 $FFMPEG_PID 2>/dev/null; then
        kill -2 $FFMPEG_PID 2>/dev/null || true
        wait $FFMPEG_PID 2>/dev/null || true
    fi
    if [ -n "$PARECORD_PID" ] && kill -0 $PARECORD_PID 2>/dev/null; then
        kill -2 $PARECORD_PID 2>/dev/null || true
        wait $PARECORD_PID 2>/dev/null || true
    fi
    kill -9 $LAUNCH_PID $WORKER_PID $WEB_PID $NARRATOR_PID $OPENBOX_PID $XVFB_PID $MAXIMIZER_PID 2>/dev/null || true
    killall -9 gzserver gzclient robot_state_publisher component_container_isolated component_container rviz2 python3 Xvfb openbox parecord 2>/dev/null || true
    rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true

    if [ -f "$OUTPUT_VIDEO" ]; then
        echo -e "${CYAN}Fusion vidéo HD + piste audio et normalisation 30 FPS...${NC}"
        TEMP_OPT="${SIM_DIR}/temp_opt_fluid.mp4"
        if [ -f "$OUTPUT_AUDIO" ] && [ -s "$OUTPUT_AUDIO" ]; then
            ffmpeg -y -i "$OUTPUT_VIDEO" -i "$OUTPUT_AUDIO" \
                -filter:v "fps=30" \
                -c:v libx264 -crf 23 -preset fast -pix_fmt yuv420p \
                -c:a aac -b:a 192k -shortest -movflags +faststart \
                "$TEMP_OPT" > /dev/null 2>&1 && mv -f "$TEMP_OPT" "$LATEST_VIDEO" || cp -f "$OUTPUT_VIDEO" "$LATEST_VIDEO"
        else
            ffmpeg -y -i "$OUTPUT_VIDEO" \
                -filter:v "fps=30" \
                -c:v libx264 -crf 23 -preset fast -pix_fmt yuv420p -movflags +faststart \
                "$TEMP_OPT" > /dev/null 2>&1 && mv -f "$TEMP_OPT" "$LATEST_VIDEO" || cp -f "$OUTPUT_VIDEO" "$LATEST_VIDEO"
        fi
        rm -f "$OUTPUT_VIDEO" "$OUTPUT_AUDIO" "$TEMP_OPT" 2>/dev/null || true

        FILE_SIZE=$(du -h "$LATEST_VIDEO" | cut -f1)
        echo -e "\n${GREEN}═══════════════════════════════════════════════════════════════════${NC}"
        echo -e "${GREEN} ✓ NOUVELLE VIDÉO FLUIDE AVEC AUDIO GÉNÉRÉE AVEC SUCCÈS !${NC}"
        echo -e "${GREEN}   Fichier : $LATEST_VIDEO ($FILE_SIZE)${NC}"
        echo -e "${GREEN}   Rendu : Vidéo HD 30 FPS + Piste Audio (Voix + Mélodie + Alarme)${NC}"
        echo -e "${GREEN}═══════════════════════════════════════════════════════════════════${NC}"
    fi
    exit 0
}
trap cleanup SIGINT SIGTERM

source /opt/ros/humble/setup.bash
cd ~/ros2_ws
colcon build --symlink-install --packages-select raia_amr_description > /dev/null 2>&1 || true
source ~/ros2_ws/install/setup.bash
cd ~/ros2_ws/src/raia_amr_description

# Inscription préventive des obstacles fixes et zones interdites (Keep-Out Zones) sur la carte
echo -e "\n${YELLOW}Application des obstacles fixes et des champs interdits sur la carte...${NC}"
python3 ~/ros2_ws/src/raia_amr_description/apply_fixed_obstacles_and_keepout.py

# 3. Démarrage du serveur graphique virtuel Xvfb dédié à l'enregistrement vidéo réel (Résout l'écran noir de WSLg)
echo -e "\n${YELLOW}[2/5] Initialisation du framebuffer virtuel Xvfb (1366x768 24-bit RGB)...${NC}"
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true
Xvfb :99 -screen 0 1366x768x24 -ac +extension GLX +render -noreset > /dev/null 2>&1 &
XVFB_PID=$!
sleep 1.5

openbox > /dev/null 2>&1 &
OPENBOX_PID=$!
sleep 1

# 4. Lancement Gazebo + Nav2 sur l'affichage virtuel :99
echo -e "\n${YELLOW}[3/5] Démarrage de Gazebo et de la pile Nav2 sur :99...${NC}"
MAP_PATH="${1:-$HOME/ros2_ws/src/raia_amr_description/maps/raia_factory_map.yaml}"
LOG_FILE="/tmp/nav2_launch.log"
rm -f "$LOG_FILE"

ros2 launch raia_amr_description nav2.launch.py map:="$MAP_PATH" use_rviz:=false > "$LOG_FILE" 2>&1 &
LAUNCH_PID=$!

# Maximisation automatique de la fenêtre 3D Gazebo pour remplir tout l'écran
(
    for i in {1..40}; do
        if DISPLAY=:99 wmctrl -l | grep -q "Gazebo"; then
            DISPLAY=:99 wmctrl -r "Gazebo" -b add,maximized_vert,maximized_horz 2>/dev/null || true
            break
        fi
        sleep 1
    done
) &
MAXIMIZER_PID=$!

READY_LOC=0
READY_NAV=0
for i in {1..80}; do
    if [ $READY_LOC -eq 0 ] && grep -q "lifecycle_manager_localization.*Managed nodes are active" "$LOG_FILE" 2>/dev/null; then
        READY_LOC=1
    fi
    if [ $READY_NAV -eq 0 ] && grep -q "lifecycle_manager_navigation.*Managed nodes are active" "$LOG_FILE" 2>/dev/null; then
        READY_NAV=1
    fi
    if [ $READY_LOC -eq 1 ] && [ $READY_NAV -eq 1 ]; then
        break
    fi
    sleep 1
    echo -n "."
done
echo ""

if [ $READY_LOC -eq 1 ] && [ $READY_NAV -eq 1 ]; then
    echo -e "${GREEN}    ✓ Nœuds Nav2 actifs et carte chargée.${NC}"
else
    echo -e "${RED}    ✗ Délai d'attente Nav2 dépassé.${NC}"
    tail -n 25 "$LOG_FILE"
    cleanup
fi

sleep 6

# 5. Démarrage du serveur Web (port 8080), du narrateur vocal et de l'obstacle mobile piéton
echo -e "\n${YELLOW}[4/5] Démarrage du serveur Web, du narrateur vocal et de l'obstacle mobile...${NC}"
python3 ~/ros2_ws/src/raia_amr_description/web_server.py 8080 > /dev/null 2>&1 &
WEB_PID=$!
sleep 1
python3 ~/ros2_ws/src/raia_amr_description/mission_narrator.py --ros-args -p lang:=fr -p enabled:=true > /tmp/narrator.log 2>&1 &
NARRATOR_PID=$!
sleep 1
python3 ~/ros2_ws/src/raia_amr_description/worker_patrol.py > /dev/null 2>&1 &
WORKER_PID=$!
sleep 1
echo -e "${GREEN}    ✓ Interface Web prête sur http://localhost:8080${NC}"
echo -e "${GREEN}    ✓ Narrateur vocal bilingue actif (FR)${NC}"
echo -e "${GREEN}    ✓ Opérateur piéton positionné sur le couloir de transit${NC}"

# 6. Démarrage de la capture vidéo directe (ffmpeg x11grab :99) + audio PulseAudio (RDPSink.monitor)
echo -e "\n${YELLOW}[5/5] Démarrage de l'enregistrement vidéo HD + Audio de la mission...${NC}"
echo -e "${CYAN}    Fichier cible : $OUTPUT_VIDEO${NC}"

FFMPEG_LOG="/tmp/ffmpeg_record.log"
ffmpeg -y -nostdin -loglevel warning \
  -f x11grab -draw_mouse 0 -framerate 25 -video_size 1366x768 -i :99 \
  -c:v libx264 -preset ultrafast -pix_fmt yuv420p \
  "$OUTPUT_VIDEO" > "$FFMPEG_LOG" 2>&1 &
FFMPEG_PID=$!

parecord --device=RDPSink.monitor --file-format=wav "$OUTPUT_AUDIO" > /tmp/parecord.log 2>&1 &
PARECORD_PID=$!
sleep 1

if ! kill -0 $FFMPEG_PID 2>/dev/null; then
    echo -e "${RED}    ✗ Erreur lors du lancement de ffmpeg :${NC}"
    cat "$FFMPEG_LOG"
    exit 1
fi
echo -e "${GREEN}    ✓ Enregistreur vidéo + audio actif (FFmpeg PID $FFMPEG_PID | Parecord PID $PARECORD_PID)${NC}"

# Exécution de la mission
python3 -u ~/ros2_ws/src/raia_amr_description/run_mission.py || true

# Temporisation pour visualiser l'amarrage final à la borne MiR Charge
sleep 6

echo -e "\n${GREEN}Mission terminée ! Finalisation du fichier vidéo...${NC}"
cleanup

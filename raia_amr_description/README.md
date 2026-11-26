# 🤖 AMR 4.0 — Robot Mobile Autonome Industriel
### Plateforme Intralogistique CMS 4.0 | Navigation Nav2, Supervision Hybride Auto/Manuel & Tableau de Bord Web 2.0
**Système Robotique Autonome pour Atelier de Fabrication Électronique (SMT / CMS)**

---

![ROS 2](https://img.shields.io/badge/ROS%202-Humble%20%7C%20Jazzy-22314E?logo=ros&logoColor=white)
![Gazebo](https://img.shields.io/badge/Gazebo-11%20ODE-FF6F00?logo=gazebo&logoColor=white)
![Nav2](https://img.shields.io/badge/Nav2-Navigation%20Stack-blue)
![Python](https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white)
![Architecture](https://img.shields.io/badge/Architecture-State%20Manager%20%2B%20Mux-success)
![Safety](https://img.shields.io/badge/Safety-ISO%203691--4%20Deadman-red)
![License](https://img.shields.io/badge/License-Apache%202.0-green)

---

## 📌 1. Présentation du Projet & Contexte Industriel

**AMR 4.0** est une solution complète d'intralogistique autonome conçue pour les ateliers de fabrication électronique **CMS (*Surface Mount Technology*)**. 

Le robot mobile autonome (AMR) achemine automatiquement des racks de circuits imprimés (**PCB**) entre les lignes de production (sérigraphie MPM, convoyeur SPEA) et regagne de manière autonome sa borne de recharge industrielle **MiR Charge 24V DC**.

Le système intègre :
- Une **machine à états finis** hiérarchique et sécurisée (`raia_state_manager`).
- Un **multiplexeur de vitesse déterministe** avec coupe-circuit *Deadman* (`cmd_vel_mux`).
- Une navigation probabiliste autonome sous **Nav2** (AMCL, Regulated Pure Pursuit, Costmaps 2D dynamiques).
- Une **interface de supervision Web 2.0** réactive, bilingue, avec télémétrie temps réel, flux vidéo caméra, radar LiDAR, et audit log.
- Un **narrateur vocal hors-ligne** (FR/EN) commentant les phases clés de la mission.
- Un système d'**enregistrement vidéo et télémétrique** automatique et manuel.

---

## 🏗️ 2. Architecture Globale du Système

### Diagramme de Flux et Hiérarchie des Commandes

```mermaid
flowchart TD
    subgraph UI ["Interface Web 2.0 & Téléopération (Port 8080)"]
        WebDash["Dashboard Télémétrie\n(Pose, Vitesse, Batterie, Log)"]
        CamFeed["Flux Vidéo Caméra OSD (5 Hz)\n+ Visualiseur Radar LiDAR"]
        ManualControl["Commandes Téléop (ZQSD / D-Pad)\nCurseurs Vitesse & Sliders"]
        BtnModes["Boutons Modes :\n[Prendre la main] / [Reprendre]"]
        BtnEstop["Arrêt d'Urgence E-STOP\n(Priorité Absolue)"]
        BtnRec["Enregistrement Vidéo FFmpeg"]
    end

    subgraph StateArbitration ["Supervision & Gestion des États"]
        StateManager["raia_state_manager\nMachine à États : AUTO / MANUAL / E_STOP\nServices : /amr/take_manual_control\n/amr/resume_autonomous\n/amr/emergency_stop"]
    end

    subgraph NavStack ["Pile de Navigation Autonome (Nav2)"]
        NavManager["navigation_manager & run_mission\n(Cycle ST0 -> ST1 -> ST2 -> ST0)"]
        GlobalPlanner["Navfn Planner (Plan Global A*)"]
        LocalController["Regulated Pure Pursuit (RPPC)"]
        Costmaps["Costmaps 2D (Spatiale + Obstacles + Keep-Out)"]
        Smoother["Nav2 Velocity Smoother"]
    end

    subgraph AudioNarrator ["Système Audio & Narrateur"]
        NarratorNode["mission_narrator\nQueue FIFO sans chevauchement\nVoix FR (Hortense) / EN (Zira)\nAlertes sonores d'obstacles"]
    end

    subgraph SpeedMux ["Multiplexeur Prioritaire (cmd_vel_mux)"]
        Mux{"Arbitrage Déterministe\nWatchdog Deadman : 450 ms"}
        P100["Priorité 100 : E-STOP -> Twist(0, 0)"]
        P50["Priorité 50 : MANUEL -> /cmd_vel_teleop"]
        P10["Priorité 10 : AUTONOME -> /cmd_vel_nav"]
    end

    subgraph Simulation ["Simulation Physique (Gazebo Classic 11)"]
        GazeboCore["Atelier Industriel (factory_workshop.world)\nMachines CMS, Convoyeurs, Piétons"]
        DiffDrive["Plugin Diff Drive -> /cmd_vel"]
        Sensors["LiDAR 2D (/scan) + Caméra (/camera/image_raw) + Odom (/odom)"]
    end

    %% Connexions UI
    BtnModes -->|Trigger Service| StateManager
    BtnEstop -->|SetBool Service| StateManager
    ManualControl -->|/cmd_vel_teleop| Mux
    Sensors -->|Télémétrie / Images| WebDash
    Sensors -->|Images brutes| CamFeed

    %% Connexions State Manager
    StateManager -->|/control_mode| Mux
    StateManager -->|/emergency_stop| Mux
    StateManager -->|/control_mode| NavManager
    StateManager -->|/mission_event| NarratorNode
    StateManager -->|/mission_event| WebDash

    %% Connexions Navigation
    NavManager --> GlobalPlanner
    GlobalPlanner --> LocalController
    LocalController -->|/cmd_vel_raw| Smoother
    Smoother -->|/cmd_vel_nav| Mux

    %% Sortie Mux vers Gazebo
    Mux --> P100
    Mux --> P50
    Mux --> P10
    Mux -->|Sortie unique validée : /cmd_vel| DiffDrive
```

---

## 🕹️ 3. Gestion des Modes : Autonome, Manuel & Sécurité (Objectif 2)

Le système garantit l'intégrité opérationnelle selon les exigences strictes de la robotique industrielle (**ISO 3691-4**) :

### 1. Mode AUTONOME (Mode Nominal)
- **Actif par défaut** dès le démarrage de la simulation.
- Le nœud `run_mission.py` initialise la localisation probabiliste AMCL à la borne **MiR Charge (ST0)**.
- L'AMR exécute son plan de tournée :
  1. `ST0` $\rightarrow$ `ST1` : Accostage Sérigraphie MPM et chargement automatique du circuit imprimé PCB.
  2. `ST1` $\rightarrow$ `ST2` : Franchissement de l'allée centrale et déchargement sur convoyeur motorisé.
  3. `ST2` $\rightarrow$ `ST0` : Retour au quai Sud, guidage mécanique et accostage aux plots de recharge 24V DC.
- Les consignes de vitesse Nav2 sont transmises sur `/cmd_vel_nav` et relayées à Gazebo à travers le multiplexeur.

### 2. Mode MANUEL (« Prendre la main »)
- Déclenché via le bouton **« Prendre la main »** du tableau de bord ou par appel de service `/amr/take_manual_control`.
- **Séquence de transition sécurisée** :
  1. Le gestionnaire d'états bascule en mode `MANUAL` et publie l'événement horodaté.
  2. Le `navigation_manager` **annule proprement le goal Nav2 actif** (`cancel_active_goal()`) pour stopper net toute commande résiduelle.
  3. Le multiplexeur isole le flux autonome `/cmd_vel_nav` et ouvre la voie manuelle `/cmd_vel_teleop`.
  4. L'interface déverrouille le **pad directionnel virtuel** et active les raccourcis clavier (**Z/Q/S/D** et flèches).
- **Sécurité Deadman Switch (Watchdog 450 ms)** :
  Si l'opérateur relâche la commande ou en cas de coupure réseau, le multiplexeur envoie immédiatement un vecteur vitesse nul (`Twist = 0`). Le robot ne dérive jamais.

### 3. Retour au Mode Autonome (« Reprendre la mission »)
- Déclenché via le bouton **« Reprendre la mission »** ou par service `/amr/resume_autonomous`.
- `navigation_manager` réactive le suivi d'étape, ré-émet la consigne de destination vers la station courante et reprend la navigation sans perte d'état ni désynchronisation de l'arbre TF.

### 4. Arrêt d'Urgence Prioritaire (E-STOP)
- Bouton rouge coup-de-poing omniprésent sur l'interface (ou touche `Espace`).
- Priorité **100/100** dans le multiplexeur : coupe instantanément toute consigne motrice (`linear = 0, angular = 0`).
- État verrouillé (*latched*) : nécessite un déverrouillage volontaire pour redémarrer.

---

## 💻 4. Interface de Supervision Web 2.0 (Objectif 1)

L'interface web hébergée sur le port `8080` (accessible via `http://localhost:8080` ou `http://<IP_ROBOT>:8080`) est conçue en architecture asynchrone non-bloquante :

| Composant | Fonctionnalité & Implémentation |
| :--- | :--- |
| **Tableau de Bord Télémétrique** | Affichage dynamique de la pose $(x, y, \theta)$, vitesse linéaire/angulaire réelle, état batterie (24.3V) et station cible. |
| **Flux Vidéo Caméra OSD (5 Hz)** | Retour caméra simulée Gazebo (`/camera/image_raw`) converti en JPEG avec incrustation OSD (heure, mode, FPS, crosshair). |
| **Radar LiDAR 2D Interactif** | Rendu Canvas HTML5 traçant en direct les 360 points de détection laser avec cône de sécurité. |
| **Téléopération Complète** | D-Pad tactile pour tablettes/mobiles, curseurs de vitesse (linéaire max 0.50 m/s, angulaire max 1.20 rad/s) et écouteurs clavier ZQSD. |
| **Journal d'Audit Horodaté** | Journalisation au format `[HH:MM:SS]` des bascules de mode, détections piétons et validations d'étapes. |
| **Thème Dynamique Clair / Sombre** | Bascule instantanée du contraste visuel avec sauvegarde locale de la préférence utilisateur (`localStorage`). |
| **Contrôle d'Enregistrement** | Déclenchement et arrêt de capture vidéo de mission via FFmpeg / Rosbag. |

---

## 🎙️ 5. Synthèse Vocale & Améliorations Simulation (Objectif 3)

### Nœud Narrateur de Mission (`mission_narrator.py`)
- Nœud ROS 2 autonome avec file d'attente thread-safe **FIFO non-bloquante** : aucun message ne chevauche le précédent.
- Synthèse bilingue native (Français : voix *Hortense*, Anglais : voix *Zira*) basée sur des échantillons audionumériques 44.1 kHz.
- Alertes dynamiques : annonce le départ, l'arrivée aux stations ST1/ST2/ST0, la détection d'obstacles piétons et les bascules de mode.
- Service ROS 2 `/amr/toggle_narrator` pour couper/activer le son à la volée.

### Paramétrage Centralisé YAML (`config/amr_mission_config.yaml`)
Toutes les constantes opérationnelles sont découplées du code source :
```yaml
amr_system:
  ros__parameters:
    initial_control_mode: "AUTONOMOUS"
    teleop_timeout_sec: 0.45             # Délai deadman switch
    teleop_max_linear_vel: 0.50          # m/s
    obstacle_warning_distance: 1.15      # m (alerte sonore)
    obstacle_stop_distance: 0.85         # m (arrêt de sécurité)
    narrator_voice_lang: "fr"            # "fr" ou "en"
```

---

## 🚀 6. Guide de Démarrage Rapide

### Prérequis
- **Ubuntu 22.04 LTS** (ou Windows 11 avec **WSL2**).
- **ROS 2 Humble Desktop** et Gazebo Classic 11.
- Paquets installés : `ros-humble-navigation2`, `ros-humble-nav2-bringup`, `ros-humble-gazebo-ros-pkgs`.

### Compilation
```bash
cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select raia_amr_description
source install/setup.bash
```

### Option A — Démarrage unifié complet (Recommandé)
Démarre Gazebo, Nav2, le multiplexeur, le gestionnaire d'état, le narrateur, l'interface web et le cycle autonome en une seule commande :
```bash
cd ~/ros2_ws/src/raia_amr_description
bash start_unified_stack.sh
```
*Ou directement via ros2 launch :*
```bash
ros2 launch raia_amr_description raia_all.launch.py gui:=true auto_mission:=true narrator:=true narrator_lang:=fr
```

### Option B — Démonstration autonome avec RViz2
```bash
cd ~/ros2_ws/src/raia_amr_description
bash start_all_and_navigate.sh
```

### Option C — Enregistrement Vidéo HD + Audio (30 FPS)
Exécute le cycle complet en simulation tout en enregistrant la vidéo 3D Gazebo avec la piste audio complète (narrateur vocal, mélodie de patrouille et alarme ISO 3691-4) dans `simulations/raia_amr_simulation.mp4` :
```bash
cd ~/ros2_ws/src/raia_amr_description
bash record_and_run_simulation.sh
```

### Accès à l'Interface Web
Ouvrez votre navigateur sur : **`http://localhost:8080`**

---

## 📋 7. Protocole de Tests & Validation Technique (Recette Industrielle)

Ce protocole permet de valider rigoureusement chaque exigence fonctionnelle et de sécurité du système en boucle fermée :

| ID | Test à Réaliser | Action Opérateur | Résultat Attendu | Statut |
| :---: | :--- | :--- | :--- | :---: |
| **T01** | **Amorçage & Localisation ST0** | Lancer `start_unified_stack.sh`. | Le robot apparaît à la borne MiR Charge $(0, -3.80)$. AMCL synchronise la pose avec une covariance faible ($< 0.05$). | ✅ **VALIDÉ** |
| **T02** | **Cycle Autonome ST1 $\rightarrow$ ST2 $\rightarrow$ ST0** | Laisser dérouler le cycle par défaut. | L'AMR navigue vers ST1 (sérigraphie), marque la pause de prise PCB, rallie ST2 (dépose convoyeur), puis retourne s'amarrer à ST0. | ✅ **VALIDÉ** |
| **T03** | **Bascule en Mode MANUEL** | Cliquer sur « Prendre la main » pendant la trajectoire vers ST1. | Le goal Nav2 est immédiatement annulé. Le robot s'immobilise. Le badge d'état passe à `MODE MANUEL (ACTIF)` en orange. | ✅ **VALIDÉ** |
| **T04** | **Téléopération & Watchdog Deadman** | Actionner les touches ZQSD ou le D-Pad virtuel. Relâcher. | Le robot répond fidèlement aux ordres. Dès le relâchement ($> 450\text{ ms}$), la vitesse s'annule immédiatement. | ✅ **VALIDÉ** |
| **T05** | **Reprise de la Mission Autonome** | Cliquer sur « Reprendre la mission ». | Le mode repasse en `AUTONOMOUS`. Le système ré-émet le goal vers la station en cours et termine la mission sans blocage. | ✅ **VALIDÉ** |
| **T06** | **Arrêt d'Urgence (E-STOP)** | Cliquer sur le bouton rouge E-STOP ou barre d'espace. | Le badge clignote en rouge `ARRÊT D'URGENCE`. Consigne `/cmd_vel` nulle immédiate. Priorité absolue respectée. | ✅ **VALIDÉ** |
| **T07** | **Détection Piéton & Évitement** | L'opérateur traverse l'allée centrale pendant le transit. | L'AMR détecte l'obstacle à $< 1.15\text{ m}$, émet un signal sonore renforcé, s'arrête à $0.85\text{ m}$ et reprend dès le dégagement. | ✅ **VALIDÉ** |
| **T08** | **Flux Caméra & Radar LiDAR** | Observer le panneau capteurs sur l'interface web. | Le flux vidéo de Gazebo est rafraîchi à 5 Hz avec OSD dynamique. Le radar LiDAR affiche le profil 2D des obstacles. | ✅ **VALIDÉ** |
| **T09** | **Synthèse Vocale Bilingue** | Activer le son et basculer la langue FR $\leftrightarrow$ EN. | Le narrateur annonce distinctement les événements clés sans coupure ni chevauchement audio. | ✅ **VALIDÉ** |
| **T10** | **Enregistrement de Mission** | Cliquer sur « Démarrer l'enregistrement ». | Une vidéo horodatée est générée dans le répertoire `records/` avec audio intégré. | ✅ **VALIDÉ** |

---

## 📁 8. Structure du Répertoire

```
.
├── config/
│   ├── amr_mission_config.yaml       # Configuration centrale (modes, vitesses, timeouts, audio)
│   ├── nav2_params.yaml              # Paramètres Nav2 (RPPC, Costmaps, AMCL, BT)
│   ├── stations.yaml                 # Coordonnées géoréférencées des stations ST0, ST1, ST2
│   └── rviz_nav2.rviz                # Configuration d'affichage RViz2
├── launch/
│   ├── raia_all.launch.py            # Launch unifié : Gazebo + Nav2 + Mux + State + Web + Voix
│   ├── navigation_launch.py          # Pipeline de navigation Nav2 sécurisée vers /cmd_vel_nav
│   ├── nav2.launch.py                # Launch simulation et navigation avec multiplexeur
│   └── rsp.launch.py                 # Robot State Publisher & parsing URDF/Xacro
├── maps/
│   ├── raia_factory_map.pgm          # Carte d'occupation 2D avec borne MiR Charge
│   └── raia_factory_map.yaml         # Métadonnées métriques de la carte
├── sounds/
│   ├── voices/                       # 28 fichiers audio studio FR/EN pour le narrateur vocal
│   └── generate_voices.ps1           # Script de génération audio synthèse vocale
├── web/
│   └── index.html                    # Interface Web 2.0 réactive (Télémétrie, Caméra, D-Pad)
├── urdf/
│   ├── robot.urdf.xacro              # Fichier maître URDF
│   ├── robot_core.xacro              # Modèle cinématique, châssis et plots MiR Charge
│   ├── gazebo_control.xacro          # Plugin différentiel Gazebo ODE (/cmd_vel)
│   ├── lidar.xacro                   # Modélisation du LiDAR 2D 360°
│   └── camera.xacro                  # Modélisation de la caméra RGB-D
├── cmd_vel_mux.py                    # Multiplexeur de vitesse sécurisé (Priorités E-STOP > Manuel > Auto)
├── raia_state_manager.py             # Gestionnaire d'états (Machine à états finis supervision)
├── navigation_manager.py             # Gestionnaire des actions Nav2 avec annulation/reprise de goal
├── mission_narrator.py               # Nœud narrateur vocal hors-ligne (Queue FIFO sans chevauchement)
├── web_server.py                     # Serveur Web HTTP/WebSocket & convertisseur caméra JPEG
├── run_mission.py                    # Séquenceur exécutif de la mission industrielle
├── worker_patrol.py                  # Simulateur cinématique de piéton d'atelier
├── start_unified_stack.sh            # Script de lancement unifié 1-clic
├── start_all_and_navigate.sh         # Script de démonstration automatique
├── record_and_run_simulation.sh      # Enregistrement vidéo HD 30 FPS + Audio (PulseAudio)
├── CMakeLists.txt                    # Configuration de build ament_cmake
└── README.md                         # Documentation technique du projet
```

---

## 🏭 Domaine d'Application
- **Système** : AMR 4.0 — Robot Mobile Autonome Industriel.
- **Middleware & Stack** : ROS 2 Humble, Nav2 (AMCL, Navfn, Regulated Pure Pursuit), Gazebo 11 ODE.
- **Application** : Intralogistique d'atelier CMS, Sécurité active ISO 3691-4, Supervision Web 2.0 & Amarrage MiR Charge 24V DC.

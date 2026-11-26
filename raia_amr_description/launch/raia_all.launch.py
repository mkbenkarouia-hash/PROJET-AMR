#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════════════
  FICHIER DE LANCEMENT UNIQUE & INTÉGRÉ — AMR 4.0
  Atelier Industriel 4.0 | factory_workshop.world
  Auteur : Projet Individuel — Robotique Mobile & IA (Projet Individuel)

  Orchestre le démarrage complet :
    1. Gazebo Classic avec le monde industriel factory_workshop.world
    2. Modèle robot AMR 4.0 (URDF/Xacro, Robot State Publisher, Diff Drive)
    3. Pile de navigation Nav2 (Carte SLAM, AMCL, BT Navigator, Costmaps)
    4. Multiplexeur de commande prioritaire (cmd_vel_mux : E-STOP > Manuel > Auto)
    5. Gestionnaire d'états de supervision (raia_state_manager : Auto / Manuel / E-STOP)
    6. Narrateur vocal de mission (mission_narrator : Synthèse FR/EN sans chevauchement)
    7. Interface Web 2.0 & flux vidéo caméra (web_server : Port 8080)
    8. Patrouille piéton de validation d'obstacles (worker_patrol)
    9. Séquenceur de mission autonome (run_mission amorcé après initialisation TF)
═══════════════════════════════════════════════════════════════════════════════
"""

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    SetEnvironmentVariable,
    TimerAction,
    GroupAction
)
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    pkg_name = 'raia_amr_description'
    pkg_share = get_package_share_directory(pkg_name)

    # ── 1. Variables d'environnement WSLg / FastDDS ─────────────────────────
    set_model_db = SetEnvironmentVariable('GAZEBO_MODEL_DATABASE_URI', '')
    fastdds_conf = os.path.join(pkg_share, 'config', 'fastdds_udp_only.xml')
    set_fastdds = SetEnvironmentVariable('FASTRTPS_DEFAULT_PROFILES_FILE', fastdds_conf)
    stdout_buffered = SetEnvironmentVariable('RCUTILS_LOGGING_BUFFERED_STREAM', '1')

    # ── 2. Déclaration des arguments configurables ──────────────────────────
    default_world = os.path.join(pkg_share, 'worlds', 'factory_workshop.world')
    default_map = os.path.join(pkg_share, 'maps', 'raia_factory_map.yaml')
    default_config = os.path.join(pkg_share, 'config', 'amr_mission_config.yaml')
    nav2_params = os.path.join(pkg_share, 'config', 'nav2_params.yaml')

    world_arg = DeclareLaunchArgument(
        'world', default_value=default_world,
        description='Monde Gazebo de simulation industrielle'
    )
    map_arg = DeclareLaunchArgument(
        'map', default_value=default_map,
        description='Carte métrique 2D issue du SLAM'
    )
    gui_arg = DeclareLaunchArgument(
        'gui', default_value='true',
        description='Interface graphique Gazebo'
    )
    use_rviz_arg = DeclareLaunchArgument(
        'use_rviz', default_value='false',
        description='Affichage de supervision RViz2'
    )
    worker_arg = DeclareLaunchArgument(
        'worker_patrol', default_value='true',
        description='Activation de la patrouille piéton de test'
    )
    narrator_arg = DeclareLaunchArgument(
        'narrator', default_value='true',
        description='Activation de la synthèse vocale narrateur'
    )
    narrator_lang_arg = DeclareLaunchArgument(
        'narrator_lang', default_value='fr',
        description='Langue du narrateur : "fr" ou "en"'
    )
    auto_mission_arg = DeclareLaunchArgument(
        'auto_mission', default_value='true',
        description='Démarrage automatique du cycle de mission'
    )
    web_port_arg = DeclareLaunchArgument(
        'web_port', default_value='8080',
        description='Port du serveur Web pour l\'interface de supervision'
    )

    # Références de configuration
    world = LaunchConfiguration('world')
    map_yaml = LaunchConfiguration('map')
    gui = LaunchConfiguration('gui')
    use_rviz = LaunchConfiguration('use_rviz')
    worker_patrol = LaunchConfiguration('worker_patrol')
    narrator = LaunchConfiguration('narrator')
    narrator_lang = LaunchConfiguration('narrator_lang')
    auto_mission = LaunchConfiguration('auto_mission')
    web_port = LaunchConfiguration('web_port')

    # ── 3. Robot State Publisher (Génération URDF / TF arbre robotique) ─────
    rsp = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_share, 'launch', 'rsp.launch.py')
        ),
        launch_arguments={'use_sim_time': 'true'}.items()
    )

    # ── 4. Gazebo Classic ───────────────────────────────────────────────────
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('gazebo_ros'),
                'launch', 'gazebo.launch.py'
            )
        ),
        launch_arguments={'world': world, 'gui': gui}.items()
    )

    # ── 5. Spawn du Robot AMR à la Station de Recharge MiR Charge ──────────
    spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=[
            '-topic', 'robot_description',
            '-entity', 'raia_amr',
            '-x', '0.0',
            '-y', '-3.80',
            '-z', '0.05',
            '-Y', '1.5708',
            '-timeout', '60.0'
        ],
        output='screen'
    )

    # ── 6. Localisation Nav2 (Map Server & AMCL) ───────────────────────────
    localization = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('nav2_bringup'),
                'launch', 'localization_launch.py'
            )
        ),
        launch_arguments={
            'map': map_yaml,
            'use_sim_time': 'true',
            'params_file': nav2_params,
            'autostart': 'true',
            'use_composition': 'False'
        }.items()
    )

    # ── 7. Navigation Nav2 (Planner, Controller, Smoother, Behavior Trees) ──
    # Note : utilise notre navigation_launch.py qui achemine vers /cmd_vel_nav
    navigation = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_share, 'launch', 'navigation_launch.py')
        ),
        launch_arguments={
            'use_sim_time': 'true',
            'params_file': nav2_params,
            'autostart': 'true',
            'use_composition': 'False'
        }.items()
    )

    # ── 8. Multiplexeur de Vitesse Sécurisé (cmd_vel_mux) ───────────────────
    cmd_vel_mux_node = Node(
        package=pkg_name,
        executable='cmd_vel_mux.py',
        name='raia_cmd_vel_mux',
        parameters=[default_config, {'use_sim_time': True}],
        output='screen'
    )

    # ── 9. Arbitre d'État et de Modes (raia_state_manager) ─────────────────
    state_manager_node = Node(
        package=pkg_name,
        executable='raia_state_manager.py',
        name='raia_state_manager',
        parameters=[default_config, {'use_sim_time': True}],
        output='screen'
    )

    # ── 10. Narrateur Vocal de Mission (mission_narrator) ───────────────────
    narrator_node = Node(
        package=pkg_name,
        executable='mission_narrator.py',
        name='raia_mission_narrator',
        parameters=[
            default_config,
            {
                'use_sim_time': True,
                'narrator_voice_lang': narrator_lang,
                'narrator_enabled': narrator
            }
        ],
        condition=IfCondition(narrator),
        output='screen'
    )

    # ── 11. Serveur Web 2.0 & Télémétrie / Caméra (web_server) ─────────────
    web_server_node = Node(
        package=pkg_name,
        executable='web_server.py',
        name='raia_web_server',
        parameters=[
            default_config,
            {'use_sim_time': True, 'web_port': web_port}
        ],
        output='screen'
    )

    # ── 12. Simulateur Piéton / Obstacle Mobile (worker_patrol) ────────────
    worker_patrol_node = Node(
        package=pkg_name,
        executable='worker_patrol.py',
        name='worker_patrol_node',
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(worker_patrol),
        output='screen'
    )

    # ── 13. Séquenceur de Mission Autonome (run_mission) ───────────────────
    # Démarré avec un délai de 12 secondes pour garantir la convergence AMCL et TF
    run_mission_node = Node(
        package=pkg_name,
        executable='run_mission.py',
        name='raia_mission_runner',
        output='screen'
    )

    delayed_mission = TimerAction(
        period=12.0,
        actions=[run_mission_node]
    )

    # ── 14. RViz2 (Optionnel) ──────────────────────────────────────────────
    rviz_nav2_config = os.path.join(pkg_share, 'config', 'rviz_nav2.rviz')
    rviz2_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', rviz_nav2_config] if os.path.exists(rviz_nav2_config) else [],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(use_rviz),
        output='screen'
    )

    # ── Assemblage du LaunchDescription ────────────────────────────────────
    return LaunchDescription([
        set_model_db,
        set_fastdds,
        stdout_buffered,

        world_arg,
        map_arg,
        gui_arg,
        use_rviz_arg,
        worker_arg,
        narrator_arg,
        narrator_lang_arg,
        auto_mission_arg,
        web_port_arg,

        rsp,
        gazebo,
        spawn_entity,
        localization,
        navigation,

        cmd_vel_mux_node,
        state_manager_node,
        narrator_node,
        web_server_node,
        worker_patrol_node,
        rviz2_node,

        # Mission autonome conditionnelle avec temporisation de sécurité
        GroupAction(
            condition=IfCondition(auto_mission),
            actions=[delayed_mission]
        )
    ])

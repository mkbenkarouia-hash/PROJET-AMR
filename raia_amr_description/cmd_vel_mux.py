#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════════════
  MULTIPLEXEUR DE VITESSE SÉCURISÉ & PRIORITAIRE — AMR 4.0
  Atelier Industriel 4.0 | factory_workshop.world
  Auteur : Projet Individuel — Robotique Mobile & IA (Projet Individuel / Projet Master)

  Rôle :
    Garantit l'absence totale de collision de topics entre la navigation Nav2
    et la téléopération manuelle (Deadman switch intégré).
    
    Hiérarchie stricte des priorités :
      1. ARRÊT D'URGENCE (Priorité 100) : Consigne Twist nulle immédiate.
      2. MODE MANUEL    (Priorité 50)  : /cmd_vel_teleop relayé si actif (< 0.45s).
      3. MODE AUTONOME  (Priorité 10)  : /cmd_vel_nav relayé depuis Nav2.

    Sortie unique vers le simulateur Gazebo : /cmd_vel
═══════════════════════════════════════════════════════════════════════════════
"""

import time
from typing import Optional

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import Twist
from std_msgs.msg import String, Bool


class CmdVelMux(Node):
    """
    Multiplexeur de vitesse ROS 2 haute fidélité avec surveillance temporelle.
    """

    def __init__(self):
        super().__init__(
            "raia_cmd_vel_mux",
            parameter_overrides=[Parameter("use_sim_time", Parameter.Type.BOOL, True)]
        )

        # ── Paramètres configurables
        self.declare_parameter("teleop_timeout_sec", 0.45)
        self.declare_parameter("nav_timeout_sec", 0.60)
        self.teleop_timeout = self.get_parameter("teleop_timeout_sec").get_parameter_value().double_value
        self.nav_timeout = self.get_parameter("nav_timeout_sec").get_parameter_value().double_value

        # ── États internes
        self._current_mode = "AUTONOMOUS"
        self._estop_active = False
        self._last_teleop_time = 0.0
        self._last_nav_time = 0.0
        self._last_teleop_msg: Optional[Twist] = None
        self._last_nav_msg: Optional[Twist] = None

        # ── Souscriptions
        # 1. État du système depuis le state manager
        self.sub_mode = self.create_subscription(
            String, "/control_mode", self._mode_callback, 10
        )
        self.sub_estop = self.create_subscription(
            Bool, "/emergency_stop", self._estop_callback, 10
        )

        # 2. Flux de vitesses entrants
        self.sub_teleop = self.create_subscription(
            Twist, "/cmd_vel_teleop", self._teleop_callback, 10
        )
        self.sub_nav = self.create_subscription(
            Twist, "/cmd_vel_nav", self._nav_callback, 10
        )

        # ── Publication finale vers Gazebo diff_drive
        self.pub_cmd_vel = self.create_publisher(Twist, "/cmd_vel", 10)

        # ── Boucle de routage déterministe à 25 Hz (40 ms)
        # Toutes les 40 ms, le multiplexeur choisit UNE seule source de vitesse à envoyer aux moteurs (/cmd_vel)
        self.timer = self.create_timer(0.04, self._mux_loop)

        self.get_logger().info("✓ [CMD_VEL_MUX] Multiplexeur de commande opérationnel.")

    def _mode_callback(self, msg: String):
        """Reçoit le mode actif publié par raia_state_manager (AUTONOMOUS, MANUAL, EMERGENCY_STOP)."""
        self._current_mode = msg.data

    def _estop_callback(self, msg: Bool):
        """Reçoit l'état d'arrêt d'urgence matériel/logiciel (/emergency_stop)."""
        self._estop_active = msg.data

    def _teleop_callback(self, msg: Twist):
        """Mémorise la dernière commande manuelle (clavier/Web) et l'heure exacte de réception."""
        self._last_teleop_msg = msg
        self._last_teleop_time = time.time()

    def _nav_callback(self, msg: Twist):
        """Mémorise la dernière consigne de vitesse générée par Nav2 (Regulated Pure Pursuit)."""
        self._last_nav_msg = msg
        self._last_nav_time = time.time()

    def _mux_loop(self):
        """
        Arbitrage déterministe par priorité stricte :
          Niveau 1 (Priorité 100) : E-STOP -> Vitesse nulle immédiate.
          Niveau 2 (Priorité 50)  : MANUEL -> Relaye /cmd_vel_teleop uniquement si < 450 ms (Deadman Switch).
          Niveau 3 (Priorité 10)  : AUTONOME -> Relaye /cmd_vel_nav si le flux Nav2 est actif (< 600 ms).
        """
        now = time.time()
        out_msg = Twist()

        # Priorité 1 : Arrêt d'urgence (bloque toute consigne motrice)
        if self._estop_active or self._current_mode == "EMERGENCY_STOP":
            self.pub_cmd_vel.publish(out_msg)
            return

        # Priorité 2 : Mode Manuel (Téléopération sécurisée par Watchdog Deadman)
        if self._current_mode == "MANUAL":
            # Si la dernière commande manuelle date de moins de 0.45s, on l'applique
            if (now - self._last_teleop_time) <= self.teleop_timeout and self._last_teleop_msg is not None:
                out_msg = self._last_teleop_msg
            else:
                # Deadman switch : arrêt immédiat si l'opérateur relâche ou si le Wi-Fi coupe (> 450 ms)
                out_msg = Twist()
            self.pub_cmd_vel.publish(out_msg)
            return

        # Priorité 3 : Mode Autonome (Navigation Nav2)
        if self._current_mode == "AUTONOMOUS":
            if (now - self._last_nav_time) <= self.nav_timeout and self._last_nav_msg is not None:
                out_msg = self._last_nav_msg
            else:
                # Sécurité si Nav2 ne publie plus de consignes
                out_msg = Twist()
            self.pub_cmd_vel.publish(out_msg)
            return

        # Par défaut : sécurité (vitesse nulle)
        self.pub_cmd_vel.publish(out_msg)


def main(args=None):
    rclpy.init(args=args)
    node = CmdVelMux()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, Exception):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            try:
                rclpy.shutdown()
            except Exception:
                pass


if __name__ == "__main__":
    main()

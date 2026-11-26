#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════════════
  GESTIONNAIRE D'ÉTATS ET DE MODES DE CONDUITE — AMR 4.0
  Atelier Industriel 4.0 | factory_workshop.world
  Auteur : Projet Individuel — Robotique Mobile & IA (Projet Individuel / Projet Master)
  
  Rôle :
    Nœud central autoritaire garantissant la gestion des modes :
      - AUTONOMOUS : Mission autonome Nav2 active par défaut
      - MANUAL     : Prise de main opérateur sécurisée (annulation Nav2, téléop)
      - EMERGENCY_STOP : Arrêt d'urgence prioritaire absolu ISO 3691-4

    Fournit les services ROS 2 :
      - /amr/take_manual_control (std_srvs/srv/Trigger)
      - /amr/resume_autonomous   (std_srvs/srv/Trigger)
      - /amr/emergency_stop      (std_srvs/srv/SetBool)
      - /amr/get_mode            (std_srvs/srv/Trigger)
═══════════════════════════════════════════════════════════════════════════════
"""

import time
import json
from enum import Enum
from typing import Optional

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from std_msgs.msg import String, Bool
from std_srvs.srv import Trigger, SetBool
from geometry_msgs.msg import Twist


class ControlMode(Enum):
    """Énumération stricte des modes opérationnels du robot mobile."""
    AUTONOMOUS = "AUTONOMOUS"
    MANUAL = "MANUAL"
    EMERGENCY_STOP = "EMERGENCY_STOP"


class RAIAStateManager(Node):
    """
    Nœud propriétaire unique de l'état du système.
    Toute bascule de mode passe obligatoirement par ce nœud.
    """

    def __init__(self):
        super().__init__(
            "raia_state_manager",
            parameter_overrides=[Parameter("use_sim_time", Parameter.Type.BOOL, True)]
        )

        # ── Paramètres déclarés
        self.declare_parameter("initial_mode", "AUTONOMOUS")
        self.declare_parameter("teleop_timeout_sec", 0.45)

        init_mode_str = self.get_parameter("initial_mode").get_parameter_value().string_value
        try:
            self._current_mode = ControlMode[init_mode_str.upper()]
        except KeyError:
            self._current_mode = ControlMode.AUTONOMOUS

        self._estop_active = (self._current_mode == ControlMode.EMERGENCY_STOP)
        self._last_event_text = f"Système initialisé en mode {self._current_mode.value}."

        # ── Publications d'état
        self.pub_mode = self.create_publisher(String, "/control_mode", 10)
        self.pub_estop = self.create_publisher(Bool, "/emergency_stop", 10)
        self.pub_event = self.create_publisher(String, "/mission_event", 10)
        self.pub_cmd_stop = self.create_publisher(Twist, "/cmd_vel_teleop", 10)

        # ── Services de commande de mode
        self.srv_take_manual = self.create_service(
            Trigger, "/amr/take_manual_control", self._handle_take_manual
        )
        self.srv_resume_auto = self.create_service(
            Trigger, "/amr/resume_autonomous", self._handle_resume_auto
        )
        self.srv_estop = self.create_service(
            SetBool, "/amr/emergency_stop", self._handle_estop
        )
        self.srv_get_mode = self.create_service(
            Trigger, "/amr/get_mode", self._handle_get_mode
        )

        # ── Souscription d'urgence directe (topic physique ou IHM)
        self.sub_estop_topic = self.create_subscription(
            Bool, "/emergency_stop_request", self._handle_estop_topic, 10
        )

        # ── Timer de diffusion de l'état (10 Hz)
        self.timer_state = self.create_timer(0.1, self._publish_heartbeat)

        self.get_logger().info(
            f"✓ [STATE_MANAGER] Gestionnaire d'état opérationnel (Mode initial: {self._current_mode.value})"
        )
        self._emit_event("INIT", f"Système démarré en mode {self._current_mode.value}.")

    @property
    def current_mode(self) -> ControlMode:
        return self._current_mode

    def _publish_heartbeat(self):
        """Diffuse périodiquement le mode et l'état E-STOP."""
        # 1. Mode courant
        mode_msg = String()
        mode_msg.data = self._current_mode.value
        self.pub_mode.publish(mode_msg)

        # 2. Booléen E-STOP
        estop_msg = Bool()
        estop_msg.data = self._estop_active
        self.pub_estop.publish(estop_msg)

    def _emit_event(self, event_type: str, description: str):
        """Formate et publie un événement horodaté pour l'IHM et le narrateur vocal."""
        payload = {
            "timestamp": round(time.time(), 3),
            "type": event_type,
            "mode": self._current_mode.value,
            "message": description
        }
        msg = String()
        msg.data = json.dumps(payload, ensure_ascii=False)
        self.pub_event.publish(msg)
        self.get_logger().info(f"[EVENT:{event_type}] {description}")

    def _send_immediate_stop(self):
        """Émet un Twist à zéro sur /cmd_vel_teleop pour immobiliser la base."""
        zero_twist = Twist()
        self.pub_cmd_stop.publish(zero_twist)

    # ── Handlers de Services ──────────────────────────────────────────────────

    def _handle_take_manual(self, request: Trigger.Request, response: Trigger.Response):
        """Interrompt la mission autonome et donne le contrôle manuel à l'opérateur."""
        if self._estop_active:
            response.success = False
            response.message = "Impossible de passer en manuel : Arrêt d'urgence (E-STOP) actif !"
            return response

        self._current_mode = ControlMode.MANUAL
        self._send_immediate_stop()
        self._emit_event("MODE_SWITCH_MANUAL", "Prise de contrôle manuel par l'opérateur. Mission Nav2 interrompue.")

        response.success = True
        response.message = "Mode MANUEL activé. La base mobile est à l'écoute des commandes de téléopération."
        return response

    def _handle_resume_auto(self, request: Trigger.Request, response: Trigger.Response):
        """Rétrocède le contrôle à la pile de navigation autonome Nav2."""
        if self._estop_active:
            response.success = False
            response.message = "Impossible de reprendre la mission : Arrêt d'urgence (E-STOP) actif !"
            return response

        self._current_mode = ControlMode.AUTONOMOUS
        self._emit_event("MODE_SWITCH_AUTO", "Reprise de la mission autonome Nav2.")

        response.success = True
        response.message = "Mode AUTONOME réengagé. Reprise de la navigation."
        return response

    def _handle_estop(self, request: SetBool.Request, response: SetBool.Response):
        """Active ou désactive l'arrêt d'urgence sécurisé."""
        if request.data:
            # Activation E-STOP
            self._estop_active = True
            self._current_mode = ControlMode.EMERGENCY_STOP
            self._send_immediate_stop()
            self._emit_event("EMERGENCY_STOP", "Arrêt d'urgence déclenché ! Coupure totale de motricité.")
            response.success = True
            response.message = "ARRÊT D'URGENCE ACTIVÉ : Moteurs consignés à 0 m/s."
        else:
            # Réarmement / Déverrouillage E-STOP
            self._estop_active = False
            # Par sécurité industrielle, retour en mode MANUEL en attente d'une action délibérée
            self._current_mode = ControlMode.MANUAL
            self._send_immediate_stop()
            self._emit_event("ESTOP_RELEASED", "Arrêt d'urgence déverrouillé. Système en attente (Mode Manuel).")
            response.success = True
            response.message = "Arrêt d'urgence désengagé. Le système est réarmé en mode Manuel sécurisé."

        return response

    def _handle_get_mode(self, request: Trigger.Request, response: Trigger.Response):
        """Retourne le mode courant et son état."""
        response.success = True
        response.message = self._current_mode.value
        return response

    def _handle_estop_topic(self, msg: Bool):
        """Réception directe d'une demande E-STOP par topic."""
        req = SetBool.Request()
        req.data = msg.data
        resp = SetBool.Response()
        self._handle_estop(req, resp)


def main(args=None):
    rclpy.init(args=args)
    node = RAIAStateManager()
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

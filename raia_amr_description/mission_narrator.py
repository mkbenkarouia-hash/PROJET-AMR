#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════════════
  MODULE NARRATEUR VOCAL DE MISSION — AMR 4.0
  Atelier Industriel 4.0 | factory_workshop.world
  Auteur : Projet Individuel — Robotique Mobile & IA (Projet Individuel / Projet Master)

  Rôle :
    Nœud autonome commentant les événements opérationnels en voix naturelle.
    - Synthèse audio hors-ligne via fichiers WAV pré-rendus ou espeak-ng.
    - File d'attente FIFO thread-safe garantissant l'absence de chevauchement.
    - Bilingue (Français 'fr' / Anglais 'en') paramétrable à chaud.
    - Capté nativement dans l'enregistrement vidéo de simulation.
═══════════════════════════════════════════════════════════════════════════════
"""

import os
import sys
import time
import json
import queue
import threading
import subprocess
from typing import Optional

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from std_msgs.msg import String
from std_srvs.srv import SetBool, Trigger


class MissionNarrator(Node):
    """
    Nœud narrateur vocal accompagnant les phases de la mission autonome et manuelle.
    """

    def __init__(self):
        super().__init__(
            "raia_mission_narrator",
            parameter_overrides=[Parameter("use_sim_time", Parameter.Type.BOOL, True)]
        )

        # ── Paramètres déclarés
        self.declare_parameter("enabled", True)
        self.declare_parameter("lang", "fr")  # "fr" ou "en"
        self._enabled = self.get_parameter("enabled").get_parameter_value().bool_value
        self._lang = self.get_parameter("lang").get_parameter_value().string_value.lower()

        # ── Répertoire des sons vocaux
        pkg_dir = os.path.dirname(os.path.realpath(__file__))
        self.voices_dir = os.path.join(pkg_dir, "sounds", "voices")

        # ── File d'attente vocale FIFO
        self.speech_queue = queue.Queue()
        self.is_running = True
        self._last_spoken_key = ""
        self._last_spoken_time = 0.0

        # ── Souscriptions
        self.sub_event = self.create_subscription(
            String, "/mission_event", self._on_event, 10
        )
        self.sub_state = self.create_subscription(
            String, "/mission_state", self._on_mission_state, 10
        )
        self.sub_say = self.create_subscription(
            String, "/amr/narrator_say", self._on_direct_say, 10
        )

        # ── Services de contrôle
        self.srv_toggle = self.create_service(
            SetBool, "/amr/toggle_narrator", self._on_toggle_narrator
        )
        self.srv_lang = self.create_service(
            SetBool, "/amr/set_narrator_lang_en", self._on_set_lang
        )

        # ── Démarrage du thread de lecture audio
        self.worker_thread = threading.Thread(target=self._speech_worker, daemon=True)
        self.worker_thread.start()

        self.get_logger().info(
            f"✓ [NARRATOR] Nœud Narrateur Vocal actif (Langue: {self._lang.upper()}, Actif: {self._enabled})"
        )

    def _on_toggle_narrator(self, req: SetBool.Request, resp: SetBool.Response):
        self._enabled = req.data
        resp.success = True
        resp.message = f"Narrateur vocal {'activé' if self._enabled else 'coupé'}."
        self.get_logger().info(resp.message)
        return resp

    def _on_set_lang(self, req: SetBool.Request, resp: SetBool.Response):
        self._lang = "en" if req.data else "fr"
        resp.success = True
        resp.message = f"Langue du narrateur configurée sur : {self._lang.upper()}."
        self.get_logger().info(resp.message)
        return resp

    def _on_direct_say(self, msg: String):
        """Reçoit une demande directe de parole (nom de fichier ou texte libre)."""
        if self._enabled:
            self.speech_queue.put(msg.data)

    def _on_event(self, msg: String):
        """Écoute les événements JSON structurés émis par raia_state_manager."""
        if not self._enabled:
            return
        try:
            data = json.loads(msg.data)
            evt_type = data.get("type", "")

            # Mappage des événements vers les fichiers audio
            mapping = {
                "INIT": "voc_depart_st0.wav",
                "MODE_SWITCH_MANUAL": "voc_mode_manuel.wav",
                "MODE_SWITCH_AUTO": "voc_mode_auto.wav",
                "EMERGENCY_STOP": "voc_arret_urgence.wav",
                "ESTOP_RELEASED": "voc_estop_desengage.wav",
            }
            if evt_type in mapping:
                self._enqueue_sound(mapping[evt_type])
        except Exception:
            pass

    def _on_mission_state(self, msg: String):
        """Réagit aux changements d'états de la mission autonome."""
        if not self._enabled:
            return
        st = msg.data

        # Mappage des états de mission
        if "NAVIGATING_ST1" in st or "ST1 (Prise PCB)" in st:
            self._enqueue_sound("voc_nav_st1.wav")
        elif "ST1_ARRIVED" in st or "CHARGING_PCB" in st:
            self._enqueue_sound("voc_chargement_pcb.wav")
        elif "NAVIGATING_ST2" in st or "ST2 (Dépose PCB)" in st:
            self._enqueue_sound("voc_nav_st2.wav")
        elif "ST2_ARRIVED" in st or "UNLOADING_PCB" in st:
            self._enqueue_sound("voc_depose_pcb.wav")
        elif "RETURNING_ST0" in st or "ST0 (Recharge)" in st:
            self._enqueue_sound("voc_retour_st0.wav")
        elif "DOCKED" in st or "DOCKED_AT_MIR" in st:
            self._enqueue_sound("voc_amarrage_mir.wav")
        elif "OBSTACLE_MOBILE_DETECTED_STOP" in st:
            self._enqueue_sound("voc_obstacle_detecte.wav")
        elif "OBSTACLE_CLEARED" in st:
            self._enqueue_sound("voc_obstacle_degage.wav")

    def _enqueue_sound(self, sound_key: str):
        """Ajoute un fichier sonore à la file avec filtre anti-répétition rapide."""
        now = time.time()
        # Si le même son a été joué il y a moins de 3 secondes, on ignore
        if sound_key == self._last_spoken_key and (now - self._last_spoken_time) < 3.0:
            return

        self._last_spoken_key = sound_key
        self._last_spoken_time = now
        self.speech_queue.put(sound_key)

    def _speech_worker(self):
        """Thread consommateur FIFO de la file d'attente vocale."""
        while self.is_running:
            try:
                item = self.speech_queue.get(timeout=0.2)
            except queue.Empty:
                continue

            if not self._enabled:
                self.speech_queue.task_done()
                continue

            # Gestion de la langue
            file_to_play = item
            if self._lang == "en":
                # Transformer voc_xyz.wav en voc_en_xyz.wav
                if item.startswith("voc_") and not item.startswith("voc_en_"):
                    file_to_play = item.replace("voc_", "voc_en_", 1)

            full_path = os.path.join(self.voices_dir, file_to_play)

            if os.path.exists(full_path):
                # Lecture via paplay (PulseAudio) ou aplay (ALSA)
                try:
                    subprocess.run(
                        ["paplay", full_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=8.0
                    )
                except Exception:
                    try:
                        subprocess.run(
                            ["aplay", "-q", full_path],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=8.0
                        )
                    except Exception as e:
                        self.get_logger().warn(f"Erreur lecture audio : {e}")
            else:
                self.get_logger().debug(f"Fichier vocal introuvable : {full_path}")

            self.speech_queue.task_done()
            time.sleep(0.3)


def main(args=None):
    rclpy.init(args=args)
    node = MissionNarrator()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, Exception):
        pass
    finally:
        node.is_running = False
        node.destroy_node()
        if rclpy.ok():
            try:
                rclpy.shutdown()
            except Exception:
                pass


if __name__ == "__main__":
    main()

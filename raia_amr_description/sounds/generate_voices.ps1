# Script de génération des fichiers vocaux pour RAIA AMR Narrator
Add-Type -AssemblyName System.Speech

$soundsDir = "$PSScriptRoot\voices"
if (!(Test-Path $soundsDir)) {
    New-Item -ItemType Directory -Path $soundsDir -Force | Out-Null
}

$phrases_fr = @{
    "voc_depart_st0.wav" = "Départ de la station de recharge MiR Charge. Lancement du cycle de production.";
    "voc_nav_st1.wav" = "Navigation autonome vers la Station 1 : Sérigraphie MPM.";
    "voc_obstacle_detecte.wav" = "Alerte de sécurité : Opérateur piéton détecté dans l'allée centrale. Arrêt immédiat.";
    "voc_obstacle_degage.wav" = "Couloir de circulation dégagé. Reprise de la navigation autonome.";
    "voc_chargement_pcb.wav" = "Station 1 atteinte. Chargement de la carte électronique sérigraphiée.";
    "voc_nav_st2.wav" = "Navigation vers la Station 2 : Convoyeur de transfert.";
    "voc_evitement_chariot.wav" = "Détection d'obstacle fixe. Trajectoire d'évitement fluide du chariot de maintenance.";
    "voc_depose_pcb.wav" = "Station 2 atteinte. Dépose du circuit imprimé sur le convoyeur.";
    "voc_retour_st0.wav" = "Cycle de transport terminé. Retour vers la borne de recharge industrielle.";
    "voc_amarrage_mir.wav" = "Accostage et amarrage réussis à la borne MiR Charge. Connexion 24 volts active.";
    "voc_mode_manuel.wav" = "Prise de contrôle manuel par l'opérateur. Mission autonome suspendue.";
    "voc_mode_auto.wav" = "Mode autonome réengagé. Reprise de la navigation.";
    "voc_arret_urgence.wav" = "Arrêt d'urgence déclenché ! Coupure totale des moteurs.";
    "voc_estop_desengage.wav" = "Arrêt d'urgence désengagé. Système prêt en mode sécurisé."
}

$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SelectVoice("Microsoft Hortense Desktop")
$synth.Rate = 0  # Vitesse normale

foreach ($key in $phrases_fr.Keys) {
    $outFile = Join-Path $soundsDir $key
    $text = $phrases_fr[$key]
    Write-Host "Génération : $key -> $text"
    $synth.SetOutputToWaveFile($outFile)
    $synth.Speak($text)
    $synth.SetOutputToNull()
}

Write-Host "✓ Tous les fichiers vocaux FR ont été générés avec succès !"

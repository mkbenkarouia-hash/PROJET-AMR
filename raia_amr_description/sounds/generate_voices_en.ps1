# Script de génération des fichiers vocaux EN pour RAIA AMR Narrator
Add-Type -AssemblyName System.Speech

$soundsDir = "$PSScriptRoot\voices"

$phrases_en = @{
    "voc_en_depart_st0.wav" = "Departing from MiR Charge station. Starting industrial production cycle.";
    "voc_en_nav_st1.wav" = "Autonomous navigation to Station 1: MPM Screen Printer.";
    "voc_en_obstacle_detecte.wav" = "Safety alert: Pedestrian worker detected in central aisle. Emergency stop engaged.";
    "voc_en_obstacle_degage.wav" = "Aisle cleared. Resuming autonomous navigation.";
    "voc_en_chargement_pcb.wav" = "Station 1 reached. Loading printed circuit board.";
    "voc_en_nav_st2.wav" = "Navigating to Station 2: Conveyor transfer station.";
    "voc_en_evitement_chariot.wav" = "Fixed obstacle detected. Smooth dynamic avoidance around maintenance cart.";
    "voc_en_depose_pcb.wav" = "Station 2 reached. Unloading printed circuit board to conveyor.";
    "voc_en_retour_st0.wav" = "Transport cycle completed. Returning to industrial charging station.";
    "voc_en_amarrage_mir.wav" = "Docking successful at MiR Charge station. 24 volts charging in progress.";
    "voc_en_mode_manuel.wav" = "Manual takeover by operator. Autonomous mission paused.";
    "voc_en_mode_auto.wav" = "Autonomous mode re-engaged. Resuming navigation.";
    "voc_en_arret_urgence.wav" = "Emergency stop triggered! Full motor power cut.";
    "voc_en_estop_desengage.wav" = "Emergency stop released. System ready in safe mode."
}

$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SelectVoice("Microsoft Zira Desktop")
$synth.Rate = 0

foreach ($key in $phrases_en.Keys) {
    $outFile = Join-Path $soundsDir $key
    $text = $phrases_en[$key]
    Write-Host "Génération EN : $key -> $text"
    $synth.SetOutputToWaveFile($outFile)
    $synth.Speak($text)
    $synth.SetOutputToNull()
}

Write-Host "✓ Tous les fichiers vocaux EN ont été générés avec succès !"

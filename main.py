# Importing Libraries 
from logger import creer_fichier, ecrire_ligne
from detector import Detector
from lcd_detector import afficher_lcd
from serial_reader import ouvrir_port, lire_mesure
import time 

DUREE_ALERTE = 2.0   

TEXTES_ALERTE = {
    "PERTE_FOCUS": "NO FOCUS",
    "CIBLE_DISPARUE": "LOST",
}

# ============ Récupérer les valeurs (serial_reader) et export en csv (logger) ============

arduino = ouvrir_port("/dev/cu.usbmodem101", 9600) 
mesures = []
det = Detector()
f, writer = creer_fichier()

texte_lcd = None   
fin_alerte = 0      

print("Lecture en cours... (Ctrl+C pour arreter)")

try:
    while True:
        resultat = lire_mesure(arduino)

        if resultat is None:
            continue

        distance, distmax, distmin = resultat
        t = time.time()
        mesures.append(distance)

        evenement = det.update(t, distance)
        ecrire_ligne(writer, t, distance, distmax, distmin, det.etat, evenement)

        if distance < 0:
            print("Rien", evenement or "")
        else:
            print(distance, evenement or "")

        # Choix du texte a afficher sur l'ecran
        if evenement in TEXTES_ALERTE:
            texte = TEXTES_ALERTE[evenement]
            fin_alerte = t + DUREE_ALERTE
        elif t >= fin_alerte:
            texte = det.etat
        else:
            texte = texte_lcd    # l'alerte reste affichee

        if texte != texte_lcd:
            afficher_lcd(arduino, texte)
            texte_lcd = texte

except KeyboardInterrupt:
    print("Nombre de mesures : ", len(mesures))
    f.close()
    arduino.close()
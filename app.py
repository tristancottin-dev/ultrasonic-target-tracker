import sys
import time
from collections import deque

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

from serial_reader import ouvrir_port, lire_mesure
from logger import creer_fichier, ecrire_ligne
from detector import Detector
from lcd_detector import afficher_lcd

PORT = "/dev/cu.usbmodem101"   # a adapter
BAUDRATE = 9600
FENETRE_S = 10                 # secondes affichees sur la courbe
DUREE_ALERTE = 2.0             # secondes d'affichage d'une alerte sur le LCD

TEXTES_ALERTE = {"PERTE_FOCUS": "FOCUS!", "CIBLE_DISPARUE": "PERDUE!"}
COULEURS_ETAT = {"SUIVI": "#0aac23", "SUSPECT": "#f2a600", "PERDU": "#dc3c3d"}
COULEUR_COURBE = "#257de0"
COULEUR_ALERTE = "#dc3c3d"
COULEUR_BRUIT = "#f2a600"


class RadarWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ultrasonic Target Tracker")
        self.resize(1100, 650)

        # Ressources creees une seule fois
        self.arduino = ouvrir_port(PORT, BAUDRATE)
        self.f, self.writer = creer_fichier()
        self.det = Detector()

        # Donnees
        self.t0 = time.time()
        self.temps = deque()
        self.distances = deque()
        self.horodatages = deque()      # pour calculer les mesures par seconde
        self.marqueurs = []             # (temps relatif, objet trace)
        self.nb_alertes = 0
        self.nb_mesures = 0

        # LCD
        self.texte_lcd = None
        self.fin_alerte = 0
        self.dernier_envoi_lcd = 0

        self.en_pause = False

        self._construire_interface()


        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.lire_port)
        self.timer.start(20)

    # ------------------------------------------------------------------ UI
    def _construire_interface(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QHBoxLayout(central)

        # Courbe
        pg.setConfigOptions(antialias=True)
        self.plot = pg.PlotWidget()
        self.plot.setBackground("w")
        self.plot.setLabel("left", "Distance", units="cm")
        self.plot.setLabel("bottom", "Temps", units="s")
        self.plot.setYRange(0, 200)
        self.plot.showGrid(y=True, alpha=0.25)
        self.courbe = self.plot.plot(pen=pg.mkPen(COULEUR_COURBE, width=2))

        pointille = pg.mkPen("#878787", width=1.5, style=QtCore.Qt.PenStyle.DashLine)
        self.ligne_max = pg.InfiniteLine(angle=0, pen=pointille, label="max",
                                         labelOpts={"position": 0.95, "color": "#666"})
        self.ligne_min = pg.InfiniteLine(angle=0, pen=pointille, label="min",
                                         labelOpts={"position": 0.95, "color": "#666"})
        self.plot.addItem(self.ligne_max)
        self.plot.addItem(self.ligne_min)
        layout.addWidget(self.plot, stretch=3)

        # Panneau de droite
        panneau = QtWidgets.QVBoxLayout()
        layout.addLayout(panneau, stretch=1)

        self.lbl_distance = QtWidgets.QLabel("-- cm")
        self.lbl_distance.setStyleSheet("font-size: 40px; font-weight: 500;")
        panneau.addWidget(self._titre("Distance"))
        panneau.addWidget(self.lbl_distance)

        self.lbl_etat = QtWidgets.QLabel("SUIVI")
        self.lbl_etat.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        panneau.addWidget(self._titre("État du détecteur"))
        panneau.addWidget(self.lbl_etat)
        self._colorer_etat("SUIVI")

        self.lbl_stats = QtWidgets.QLabel("Alertes : 0\nMesures : 0\nFréquence : -- Hz")
        self.lbl_stats.setStyleSheet("font-size: 14px;")
        panneau.addWidget(self.lbl_stats)

        groupe = QtWidgets.QGroupBox("Réglages Arduino")
        form = QtWidgets.QFormLayout(groupe)
        self.spin_max = QtWidgets.QSpinBox()
        self.spin_max.setRange(15, 400)
        self.spin_max.setValue(100)
        self.spin_max.setSuffix(" cm")
        self.spin_min = QtWidgets.QSpinBox()
        self.spin_min.setRange(2, 100)
        self.spin_min.setValue(10)
        self.spin_min.setSuffix(" cm")
        bouton_envoyer = QtWidgets.QPushButton("Envoyer")
        bouton_envoyer.clicked.connect(self.envoyer_reglages)
        form.addRow("Début des bips", self.spin_max)
        form.addRow("Bip continu", self.spin_min)
        form.addRow(bouton_envoyer)
        panneau.addWidget(groupe)

        self.bouton_pause = QtWidgets.QPushButton("Pause")
        self.bouton_pause.clicked.connect(self.basculer_pause)
        panneau.addWidget(self.bouton_pause)

        panneau.addWidget(self._titre("Journal des événements"))
        self.journal = QtWidgets.QListWidget()
        self.journal.setStyleSheet("font-family: Menlo, monospace; font-size: 12px;")
        panneau.addWidget(self.journal, stretch=1)

    def _titre(self, texte):
        lbl = QtWidgets.QLabel(texte)
        lbl.setStyleSheet("color: #666; font-size: 12px; margin-top: 8px;")
        return lbl

    def _colorer_etat(self, etat):
        couleur = COULEURS_ETAT.get(etat, "#666")
        self.lbl_etat.setText(etat)
        self.lbl_etat.setStyleSheet(
            f"font-size: 22px; font-weight: 500; color: white; "
            f"background: {couleur}; border-radius: 6px; padding: 8px;"
        )

    # ------------------------------------------------------------ Donnees
    def lire_port(self):
        while self.arduino.in_waiting:
            resultat = lire_mesure(self.arduino)
            if resultat is not None:
                self.traiter_mesure(*resultat)
        if not self.en_pause:
            self.rafraichir()

    def traiter_mesure(self, distance, distmax, distmin):
        t = time.time()
        rel = t - self.t0
        self.nb_mesures += 1
        self.horodatages.append(t)

        evenement = self.det.update(t, distance)
        ecrire_ligne(self.writer, t, distance, distmax, distmin, self.det.etat, evenement)

    
        self.temps.append(rel)
        self.distances.append(distance if distance >= 0 else np.nan)
        while self.temps and self.temps[0] < rel - FENETRE_S:
            self.temps.popleft()
            self.distances.popleft()
        while self.horodatages and self.horodatages[0] < t - 1:
            self.horodatages.popleft()

        self.ligne_max.setValue(distmax)
        self.ligne_min.setValue(distmin)

        if evenement:
            self.ajouter_evenement(rel, evenement)

        self.lbl_distance.setText("Rien" if distance < 0 else f"{distance} cm")
        self._colorer_etat(self.det.etat)
        self.lbl_stats.setText(
            f"Alertes : {self.nb_alertes}\n"
            f"Mesures : {self.nb_mesures}\n"
            f"Fréquence : {len(self.horodatages)} Hz"
        )

        self.mettre_a_jour_lcd(t, evenement)

    def ajouter_evenement(self, rel, evenement):
        heure = time.strftime("%H:%M:%S")
        self.journal.insertItem(0, f"{heure}  {evenement}")
        while self.journal.count() > 200:
            self.journal.takeItem(self.journal.count() - 1)

        if evenement in TEXTES_ALERTE:
            self.nb_alertes += 1
            ligne = pg.InfiniteLine(pos=rel, angle=90, pen=pg.mkPen(COULEUR_ALERTE, width=2))
        elif evenement == "BRUIT":
            ligne = pg.InfiniteLine(pos=rel, angle=90,
                                    pen=pg.mkPen(COULEUR_BRUIT, width=1,
                                                 style=QtCore.Qt.PenStyle.DotLine))
        else:
            return
        self.plot.addItem(ligne)
        self.marqueurs.append((rel, ligne))

    def mettre_a_jour_lcd(self, t, evenement):
        if evenement in TEXTES_ALERTE:
            texte = TEXTES_ALERTE[evenement]
            self.fin_alerte = t + DUREE_ALERTE
        elif t >= self.fin_alerte:
            texte = self.det.etat
        else:
            texte = self.texte_lcd

        if texte != self.texte_lcd or t - self.dernier_envoi_lcd > 1.0:
            afficher_lcd(self.arduino, texte)
            self.texte_lcd = texte
            self.dernier_envoi_lcd = t

    def rafraichir(self):
        if not self.temps:
            return
        maintenant = self.temps[-1]
        self.courbe.setData(np.array(self.temps), np.array(self.distances), connect="finite")
        self.plot.setXRange(maintenant - FENETRE_S, maintenant, padding=0)

        garder = []
        for rel, ligne in self.marqueurs:
            if rel < maintenant - FENETRE_S:
                self.plot.removeItem(ligne)
            else:
                garder.append((rel, ligne))
        self.marqueurs = garder

    # ----------------------------------------------------------- Actions
    def envoyer_reglages(self):
        self.arduino.write(f"MAX {self.spin_max.value()}\n".encode("ascii"))
        self.arduino.write(f"MIN {self.spin_min.value()}\n".encode("ascii"))
        self.journal.insertItem(0, f"{time.strftime('%H:%M:%S')}  réglages envoyés")

    def basculer_pause(self):
        self.en_pause = not self.en_pause
        self.bouton_pause.setText("Reprendre" if self.en_pause else "Pause")

    def closeEvent(self, event):
        self.timer.stop()
        self.f.close()
        self.arduino.close()
        print(f"Session terminée : {self.nb_mesures} mesures, {self.nb_alertes} alertes")
        event.accept()


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    fenetre = RadarWindow()
    fenetre.show()
    sys.exit(app.exec())

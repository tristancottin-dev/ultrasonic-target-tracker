from collections import deque
from statistics import median


class Detector:
    def __init__(self, seuil_vitesse=400, saut_min=15, n_confirm=3, n_rien=5, taille=5, tolerance=10):
        # Reglages
        self.seuil_vitesse = seuil_vitesse   # cm/s au-dela duquel le mouvement est incoherent
        self.saut_min = saut_min             # cm : un ecart plus petit n'est jamais suspect
        self.n_confirm = n_confirm           # mesures necessaires pour confirmer un saut
        self.n_rien = n_rien                 # "rien" consecutifs avant alerte cible disparue
        self.tolerance = tolerance           # cm : ecart max entre deux mesures suspectes coherentes

        # Memoire interne
        self.etat = "SUIVI"
        self.historique = deque(maxlen=taille)
        self.t_prec = None
        self.candidat = None
        self.n_cand = 0
        self.compteur_rien = 0

    def update(self, t, distance):
        """Recoit une mesure (temps en s, distance en cm).
        Renvoie None, "SUSPECT", "BRUIT", "PERTE_FOCUS",
        "CIBLE_DISPARUE" ou "NOUVELLE_CIBLE"."""

        if distance < 0:
            self.compteur_rien += 1
            if self.compteur_rien == self.n_rien:
                self.etat = "PERDU"
                return "CIBLE_DISPARUE"
            return None

        if self.etat == "PERDU" or not self.historique:
            etait_perdu = self.etat == "PERDU"
            self._reinitialiser(t, distance)
            return "NOUVELLE_CIBLE" if etait_perdu else None

        self.compteur_rien = 0

        reference = median(self.historique)
        ecart = abs(distance - reference)
        dt = max(t - self.t_prec, 1e-3)
        vitesse = ecart / dt
        self.t_prec = t

        if vitesse > self.seuil_vitesse and ecart > self.saut_min:
            if self.etat == "SUSPECT" and abs(distance - self.candidat) <= self.tolerance:
                self.n_cand += 1
            else:
                self.etat = "SUSPECT"
                self.n_cand = 1
            self.candidat = distance

            if self.n_cand >= self.n_confirm:
                self._reinitialiser(t, distance)
                return "PERTE_FOCUS"
            return "SUSPECT"

        evenement = "BRUIT" if self.etat == "SUSPECT" else None
        self.etat = "SUIVI"
        self.candidat = None
        self.n_cand = 0
        self.historique.append(distance)
        return evenement

    def _reinitialiser(self, t, distance):
        """Repart sur une nouvelle cible."""
        self.historique.clear()
        self.historique.append(distance)
        self.t_prec = t
        self.etat = "SUIVI"
        self.candidat = None
        self.n_cand = 0
        self.compteur_rien = 0


if __name__ == "__main__":
    det = Detector()
    mesures = [50, 51, 50, 52, 51, 130, 51, 50,
               120, 121, 120, 119, -1, -1, -1, -1, -1, 80, 81]
    for i, d in enumerate(mesures):
        t = i * 0.05
        evt = det.update(t, d)
        print(f"t={t:.2f}s  d={d:4} cm  etat={det.etat:8}  {evt or ''}")
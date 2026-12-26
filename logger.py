import csv
import os
import time


def creer_fichier():
    os.makedirs("data", exist_ok=True)
    nom = f"data/session_{time.strftime('%Y-%m-%d_%H-%M-%S')}.csv"
    f = open(nom, "w", newline="", encoding="utf-8")
    writer = csv.writer(f)
    writer.writerow(["timestamp", "distance", "max", "min", "etat", "evenement"])
    print("Enregistrement dans", nom)
    return f, writer


def ecrire_ligne(writer, t, distance, distmax, distmin, etat, evenement):
    writer.writerow([t, distance, distmax, distmin, etat, evenement or ""]) 
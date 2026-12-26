# Importing Libraries 
import serial 
import time 


def ouvrir_port(port, baudrate):
    arduino = serial.Serial(port, baudrate, timeout=.1) 
    time.sleep(2.5)
    arduino.reset_input_buffer()
    return arduino


def lire_mesure(arduino):
    ligne = arduino.readline().decode(errors="ignore").strip() 
    if ligne == "" : 
        return None
    if ligne.startswith("D,"):
        morceaux = ligne.split(",")
        try:
            distance = int(morceaux[1])
            distmax = int(morceaux[2])
            distmin = int(morceaux[3])
        except (ValueError, IndexError):
            return None
        return distance, distmax, distmin
    elif ligne.startswith("OK") or ligne.startswith("ERR"):
        print(ligne)
    return None
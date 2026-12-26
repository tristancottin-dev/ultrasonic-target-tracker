def afficher_lcd(arduino, texte):
    """Envoie un texte pour la droite de la ligne 2 (8 caracteres max)."""
    texte = texte[:8]
    message = f"LCD {texte}\n"
    arduino.write(message.encode("ascii", errors="ignore"))
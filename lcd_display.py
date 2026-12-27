def show_on_lcd(arduino, text):
    """Show a short status on the right half of the LCD's second line.

    The firmware reserves 8 characters for it; the left half shows the distance.
    """
    message = f"LCD {text[:8]}\n"
    arduino.write(message.encode("ascii", errors="ignore"))

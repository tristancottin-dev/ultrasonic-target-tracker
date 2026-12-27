#include <LiquidCrystal.h>

const int trigPin = 7;
const int echoPin = 8;
const int buzzerPin = A5;
const int ledPin = 13;
const int BEEP_DURATION = 60;   // ms

// Can be changed at runtime over serial (MAX / MIN / FREQ)
int distMax = 100;     // cm, no beeping beyond this
int distMin = 10;      // cm, continuous beep below this
int beepFreq = 2500;   // Hz, the passive buzzer is loudest around 2-4 kHz

LiquidCrystal lcd(12, 11, 5, 4, 3, 2);   // RS, E, D4, D5, D6, D7

unsigned long lastBeep = 0;

// Returns the distance in cm, or -1 if no echo came back within ~5 m.
int measureDistance() {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  long duration = pulseIn(echoPin, HIGH, 30000);
  if (duration == 0) return -1;
  return duration * 0.034 / 2;   // speed of sound, round trip
}

// Left half of line 2 (columns 0-7): distance.
void showDistance(int distance) {
  String text;
  if (distance < 0 || distance > 400) {
    text = "No echo";
  } else {
    text = String(distance) + " cm";
  }
  lcd.setCursor(0, 1);
  lcd.print(text);
  // Pad with spaces to clear leftovers from a longer previous value.
  for (int i = text.length(); i < 8; i++) lcd.print(' ');
}

// Right half of line 2 (columns 8-15): status text sent by the PC.
void showStatus(String text) {
  text = text.substring(0, 8);
  lcd.setCursor(8, 1);
  lcd.print(text);
  for (int i = text.length(); i < 8; i++) lcd.print(' ');
}

// Beeps faster as the object gets closer, without blocking the loop.
void updateBuzzer(int distance) {
  if (distance < 0 || distance > distMax) {
    noTone(buzzerPin);
    digitalWrite(ledPin, LOW);
    return;
  }

  if (distance <= distMin) {
    tone(buzzerPin, beepFreq);
    digitalWrite(ledPin, HIGH);
    return;
  }

  int interval = map(distance, distMin, distMax, 80, 800);

  if (millis() - lastBeep >= interval) {
    tone(buzzerPin, beepFreq, BEEP_DURATION);
    digitalWrite(ledPin, HIGH);
    lastBeep = millis();
  }

  // The LED follows the beep: turn it off once the beep is over.
  if (millis() - lastBeep >= BEEP_DURATION) {
    digitalWrite(ledPin, LOW);
  }
}

// Commands: "LCD <text>", "MAX <cm>", "MIN <cm>", "FREQ <Hz>"
void readCommands() {
  if (Serial.available() == 0) return;

  String cmd = Serial.readStringUntil('\n');
  cmd.trim();

  // Checked first because the text itself may contain spaces.
  if (cmd.startsWith("LCD ")) {
    showStatus(cmd.substring(4));
    return;
  }

  int space = cmd.indexOf(' ');
  if (space < 0) {
    Serial.println("ERR format");
    return;
  }

  String name = cmd.substring(0, space);
  int value = cmd.substring(space + 1).toInt();

  if (name == "MAX" && value > distMin) {
    distMax = value;
    Serial.println("OK,MAX," + String(distMax));
  } else if (name == "MIN" && value >= 2 && value < distMax) {
    distMin = value;
    Serial.println("OK,MIN," + String(distMin));
  } else if (name == "FREQ" && value >= 100 && value <= 5000) {
    beepFreq = value;
    Serial.println("OK,FREQ," + String(beepFreq));
  } else {
    Serial.println("ERR " + cmd);
  }
}

void setup() {
  Serial.begin(9600);
  Serial.setTimeout(50);   // readStringUntil never waits more than 50 ms

  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);
  pinMode(buzzerPin, OUTPUT);
  pinMode(ledPin, OUTPUT);

  lcd.begin(16, 2);
  lcd.setCursor(0, 0);
  lcd.print("Parking radar");
}

void loop() {
  readCommands();

  int distance = measureDistance();

  // Data frame for the PC: D,distance,max,min
  Serial.print("D,");
  Serial.print(distance);
  Serial.print(",");
  Serial.print(distMax);
  Serial.print(",");
  Serial.println(distMin);

  showDistance(distance);
  updateBuzzer(distance);

  delay(50);
}

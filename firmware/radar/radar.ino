#include <LiquidCrystal.h>

const int trigPin = 7;
const int echoPin = 8;
const int buzzer  = A5;
const int ledRed  = 13;
const int DUREE_BIP = 60;     // ms

// Reglages modifiables
int distMax  = 100;   // au-dela (cm) : pas de bip
int distMin  = 10;    // en dessous (cm) : bip continu
int freqBip  = 2500;  // Hz

LiquidCrystal lcd(12, 11, 5, 4, 3, 2);

unsigned long dernierBip = 0;

int mesurerDistance() {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  long duree = pulseIn(echoPin, HIGH, 30000);
  if (duree == 0) return -1;
  return duree * 0.034 / 2;
}

// Colonnes 0 a 7 de la ligne 2 : la distance
void afficherDistance(int distance) {
  String texte;
  if (distance < 0 || distance > 400) {
    texte = "Rien";
  } else {
    texte = String(distance) + " cm";
  }
  lcd.setCursor(0, 1);
  lcd.print(texte);
  for (int i = texte.length(); i < 8; i++) lcd.print(' ');
}

// Colonnes 8 a 15 de la ligne 2 : le texte envoye par Python
void afficherTexte(String texte) {
  texte = texte.substring(0, 8);
  lcd.setCursor(8, 1);
  lcd.print(texte);
  for (int i = texte.length(); i < 8; i++) lcd.print(' ');
}

void gererBuzzer(int distance) {
  if (distance < 0 || distance > distMax) {
    noTone(buzzer);
    digitalWrite(ledRed, LOW);
    return;
  }

  if (distance <= distMin) {
    tone(buzzer, freqBip);
    digitalWrite(ledRed, HIGH);
    return;
  }

  int intervalle = map(distance, distMin, distMax, 80, 800);

  if (millis() - dernierBip >= intervalle) {
    tone(buzzer, freqBip, DUREE_BIP);
    digitalWrite(ledRed, HIGH);
    dernierBip = millis();
  }

  if (millis() - dernierBip >= DUREE_BIP) {
    digitalWrite(ledRed, LOW);
  }
}

// Commandes : "LCD texte", "MAX 150", "MIN 5", "FREQ 3000"
void lireCommandes() {
  if (Serial.available() == 0) return;

  String cmd = Serial.readStringUntil('\n');
  cmd.trim();

  if (cmd.startsWith("LCD ")) {
    afficherTexte(cmd.substring(4));
    return;
  }

  int espace = cmd.indexOf(' ');
  if (espace < 0) {
    Serial.println("ERR format");
    return;
  }

  String nom = cmd.substring(0, espace);
  int valeur = cmd.substring(espace + 1).toInt();

  if (nom == "MAX" && valeur > distMin) {
    distMax = valeur;
    Serial.println("OK,MAX," + String(distMax));
  } else if (nom == "MIN" && valeur >= 2 && valeur < distMax) {
    distMin = valeur;
    Serial.println("OK,MIN," + String(distMin));
  } else if (nom == "FREQ" && valeur >= 100 && valeur <= 5000) {
    freqBip = valeur;
    Serial.println("OK,FREQ," + String(freqBip));
  } else {
    Serial.println("ERR " + cmd);
  }
}

void setup() {
  Serial.begin(9600);
  Serial.setTimeout(50);

  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);
  pinMode(buzzer, OUTPUT);
  pinMode(ledRed, OUTPUT);

  lcd.begin(16, 2);
  lcd.setCursor(0, 0);
  lcd.print("Radar de recul");
}

void loop() {
  lireCommandes();

  int distance = mesurerDistance();

  Serial.print("D,");
  Serial.print(distance);
  Serial.print(",");
  Serial.print(distMax);
  Serial.print(",");
  Serial.println(distMin);

  afficherDistance(distance);
  gererBuzzer(distance);

  delay(50);
}
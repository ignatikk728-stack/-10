const int sensorPin = A0;
const int greenPin = 8;
const int yellowPin = 9;
const int redPin = 10;
const int adcMax = 1023;
const unsigned long windowMs = 1000;
const int thresholdMarker = 0xFF;

int minimumReading = adcMax;
int maximumReading = 0;
int mediumThreshold = 60;
int highThreshold = 80;
int lastPercent = -1;
int pendingMedium = 0;
bool receivingThresholds = false;
unsigned long windowStart;

void updateLeds() {
  digitalWrite(greenPin, lastPercent >= 0 && lastPercent < mediumThreshold);
  digitalWrite(yellowPin, lastPercent >= mediumThreshold && lastPercent < highThreshold);
  digitalWrite(redPin, lastPercent >= highThreshold);
}

void readThresholds() {
  while (Serial.available() > 0) {
    int value = Serial.read();
    if (value == thresholdMarker) {
      receivingThresholds = true;
      pendingMedium = 0;
    } else if (receivingThresholds) {
      if (pendingMedium == 0 && value >= 1 && value <= 99) {
        pendingMedium = value;
      } else {
        if (pendingMedium > 0 && value > pendingMedium && value <= 100) {
          mediumThreshold = pendingMedium;
          highThreshold = value;
          updateLeds();
        }
        receivingThresholds = false;
      }
    }
  }
}

void setup() {
  pinMode(greenPin, OUTPUT);
  pinMode(yellowPin, OUTPUT);
  pinMode(redPin, OUTPUT);
  updateLeds();
  Serial.begin(115200);
  windowStart = millis();
}

void loop() {
  readThresholds();
  int reading = analogRead(sensorPin);
  if (reading < minimumReading) {
    minimumReading = reading;
  }
  if (reading > maximumReading) {
    maximumReading = reading;
  }

  unsigned long now = millis();
  if (now - windowStart >= windowMs) {
    long amplitude = maximumReading - minimumReading;
    lastPercent = (amplitude * 100 + adcMax / 2) / adcMax;
    updateLeds();
    Serial.print(F("NOISE:"));
    Serial.println(lastPercent);

    minimumReading = adcMax;
    maximumReading = 0;
    windowStart = now;
  }
}

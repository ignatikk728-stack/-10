const int sensorPin = A0;
const int greenPin = 8;
const int yellowPin = 9;
const int redPin = 10;
const int buzzerPin = 11;
const int adcMax = 1023;
const int thresholdMarker = 0xFE;

const unsigned long windowMs = 1000;
const unsigned long beepMs = 150;
const unsigned long settlingMs = 200;

int minimumReading = adcMax;
int maximumReading = 0;
int lowThreshold = 30;
int mediumThreshold = 60;
int highThreshold = 80;
int lastPercent = -1;
int receivedThresholds[3];
int thresholdCount = 3;
unsigned long windowStart;

void updateLeds() {
  digitalWrite(greenPin, lastPercent >= lowThreshold && lastPercent < mediumThreshold);
  digitalWrite(yellowPin, lastPercent >= mediumThreshold && lastPercent < highThreshold);
  digitalWrite(redPin, lastPercent >= highThreshold);
}

void readThresholds() {
  while (Serial.available() > 0) {
    int value = Serial.read();
    if (value == thresholdMarker) {
      thresholdCount = 0;
    } else if (thresholdCount < 3) {
      if (value < 0 || value > 100) {
        thresholdCount = 3;
        continue;
      }
      receivedThresholds[thresholdCount++] = value;
      if (thresholdCount == 3 &&
          receivedThresholds[0] < receivedThresholds[1] &&
          receivedThresholds[1] < receivedThresholds[2]) {
        lowThreshold = receivedThresholds[0];
        mediumThreshold = receivedThresholds[1];
        highThreshold = receivedThresholds[2];
        updateLeds();
      }
    }
  }
}

void setup() {
  pinMode(greenPin, OUTPUT);
  pinMode(yellowPin, OUTPUT);
  pinMode(redPin, OUTPUT);
  pinMode(buzzerPin, OUTPUT);
  digitalWrite(buzzerPin, LOW);
  updateLeds();
  Serial.begin(115200);
  windowStart = millis();
}

void loop() {
  readThresholds();
  unsigned long now = millis();
  unsigned long elapsed = now - windowStart;
  // Skip the beep and its decay so the sensor does not measure its own buzzer.
  if (elapsed < settlingMs) {
    return;
  }

  int reading = analogRead(sensorPin);
  if (reading < minimumReading) {
    minimumReading = reading;
  }
  if (reading > maximumReading) {
    maximumReading = reading;
  }

  if (elapsed >= windowMs) {
    long amplitude = maximumReading - minimumReading;
    lastPercent = (amplitude * 100 + adcMax / 2) / adcMax;
    updateLeds();
    if (lastPercent >= highThreshold) {
      tone(buzzerPin, 2300, beepMs);
    }
    Serial.print(F("NOISE:"));
    Serial.println(lastPercent);

    minimumReading = adcMax;
    maximumReading = 0;
    windowStart = now;
  }
}

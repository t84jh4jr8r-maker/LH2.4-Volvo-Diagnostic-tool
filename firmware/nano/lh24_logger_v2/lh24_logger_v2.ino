/*
  VOLVO 940 GL - Bosch LH 2.4 Diagnostic Logger
  Firmware v2.0
  Target: Arduino Nano (ATmega328P, 5V)

  Existing source-derived channel mapping (must be verified against the actual
  ECU connector wiring diagram before connecting to the vehicle):
    A0 <- ECU pin 7   MAF signal, through the existing buffer/protection circuit
    A1 <- ECU pin 13  ECT signal, through the existing buffer/protection circuit
    A2 <- ECU pin 24  Lambda/O2 signal, through the existing buffer/protection circuit
    D2 <- ECU pin 1   RPM signal, through a verified interface/optocoupler

  IMPORTANT:
    - Read-only logger. No outputs are connected to ECU signal pins.
    - Do not use this sketch as confirmation that the ECU pinout or grounding
      instructions are correct. Verify the exact vehicle/ECU wiring diagram.
    - RPM pulses/revolution is PROVISIONAL and must be verified with a scope
      and comparison to a trusted tachometer before relying on RPM values.
    - VREF_MV and DIVIDER_CORRECTION must be calibrated with a meter.
*/

#include <Arduino.h>

// ---------- Calibration / configuration ----------
static const uint16_t VREF_MV = 5000;            // Measure Nano 5V rail
static const float DIVIDER_CORRECTION = 1.011f; // Preserve original value until calibrated
static const float PULSES_PER_REV = 2.0f;        // PROVISIONAL; verify on vehicle

static const uint8_t PIN_MAF = A0;
static const uint8_t PIN_ECT = A1;
static const uint8_t PIN_O2  = A2;
static const uint8_t PIN_RPM = 2;                // INT0 on classic Nano

static const uint32_t SAMPLE_PERIOD_MS = 100;    // 10 Hz
static const uint32_t RPM_TIMEOUT_US = 500000UL; // Report stale/zero after 0.5 s
static const uint32_t MIN_PULSE_INTERVAL_US = 500UL; // Reject implausibly short glitches

// Data quality flags
static const uint8_t FLAG_RPM_NOT_VALID = 0x01;
static const uint8_t FLAG_SAMPLE_OVERRUN = 0x02;

// ---------- RPM capture state ----------
volatile uint32_t g_lastPulseUs = 0;
volatile uint32_t g_periodUs = 0;
volatile bool g_haveFirstPulse = false;
volatile bool g_haveValidPeriod = false;

void onRpmPulse() {
  const uint32_t nowUs = micros();

  if (!g_haveFirstPulse) {
    g_lastPulseUs = nowUs;
    g_haveFirstPulse = true;
    return; // First edge establishes the reference only.
  }

  const uint32_t interval = nowUs - g_lastPulseUs; // rollover-safe unsigned subtraction

  if (interval >= MIN_PULSE_INTERVAL_US) {
    g_periodUs = interval;
    g_lastPulseUs = nowUs;
    g_haveValidPeriod = true;
  }
}

uint16_t readVoltageMilliVolts(uint8_t pin) {
  (void)analogRead(pin); // Dummy conversion after ADC mux change
  uint32_t sum = 0;

  for (uint8_t i = 0; i < 16; ++i) {
    sum += (uint16_t)analogRead(pin);
  }

  const float averageAdc = sum / 16.0f;
  const float pinMilliVolts = averageAdc * (float)VREF_MV / 1023.0f;
  const float inputMilliVolts = pinMilliVolts * DIVIDER_CORRECTION;

  if (inputMilliVolts <= 0.0f) return 0;
  if (inputMilliVolts >= 65535.0f) return 65535;
  return (uint16_t)(inputMilliVolts + 0.5f);
}

uint16_t readRpm(uint8_t &flags) {
  uint32_t periodUs;
  uint32_t lastPulseUs;
  bool havePeriod;

  noInterrupts();
  periodUs = g_periodUs;
  lastPulseUs = g_lastPulseUs;
  havePeriod = g_haveValidPeriod;
  interrupts();

  const uint32_t nowUs = micros();

  if (!havePeriod || periodUs == 0 || (uint32_t)(nowUs - lastPulseUs) > RPM_TIMEOUT_US) {
    flags |= FLAG_RPM_NOT_VALID;
    return 0;
  }

  const float rpm = 60000000.0f / ((float)periodUs * PULSES_PER_REV);
  if (rpm < 0.0f || rpm > 65535.0f) {
    flags |= FLAG_RPM_NOT_VALID;
    return 0;
  }

  return (uint16_t)(rpm + 0.5f);
}

void setup() {
  Serial.begin(115200);

  pinMode(PIN_RPM, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_RPM), onRpmPulse, FALLING);

  Serial.println(F("#LH24,2,115200"));
  Serial.println(F("#FIELDS,type,sequence,timestamp_ms,maf_mV,ect_mV,o2_mV,rpm,flags"));
}

void loop() {
  static uint32_t nextSampleMs = 0;
  static uint32_t sequence = 0;
  static bool scheduleInitialized = false;

  const uint32_t nowMs = millis();

  if (!scheduleInitialized) {
    nextSampleMs = nowMs;
    scheduleInitialized = true;
  }

  // Signed subtraction makes the deadline test safe across millis() rollover.
  if ((int32_t)(nowMs - nextSampleMs) >= 0) {
    uint8_t flags = 0;
    bool overrun = false;

    nextSampleMs += SAMPLE_PERIOD_MS;

    // Skip missed slots rather than emitting a burst of back-to-back samples.
    while ((int32_t)(nowMs - nextSampleMs) >= 0) {
      nextSampleMs += SAMPLE_PERIOD_MS;
      overrun = true;
    }

    if (overrun) flags |= FLAG_SAMPLE_OVERRUN;

    const uint16_t mafMv = readVoltageMilliVolts(PIN_MAF);
    const uint16_t ectMv = readVoltageMilliVolts(PIN_ECT);
    const uint16_t o2Mv  = readVoltageMilliVolts(PIN_O2);
    const uint16_t rpm   = readRpm(flags);

    ++sequence;

    // Protocol v2.0:
    // D,sequence,timestamp_ms,maf_mV,ect_mV,o2_mV,rpm,flags
    Serial.print(F("D,"));
    Serial.print(sequence);
    Serial.print(',');
    Serial.print(millis());
    Serial.print(',');
    Serial.print(mafMv);
    Serial.print(',');
    Serial.print(ectMv);
    Serial.print(',');
    Serial.print(o2Mv);
    Serial.print(',');
    Serial.print(rpm);
    Serial.print(',');
    Serial.println(flags);
  }
}

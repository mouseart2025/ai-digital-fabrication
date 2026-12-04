#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include "genome_config.h"
#include "mimosa_fsm.h"

namespace {

// v0.4 XIAO ESP32-S3 -> DRV8833 + 1218-N20 Worm Gearmotor + Dual Limit Switches
constexpr uint8_t kPinMotIn1 = 2;     // D1 (GPIO2) -> DRV8833 AIN1 (25 kHz ultrasonic LEDC PWM)
constexpr uint8_t kPinMotIn2 = 3;     // D2 (GPIO3) -> DRV8833 AIN2 (25 kHz ultrasonic LEDC PWM)
constexpr uint8_t kPinMotSleep = 7;   // D8 (GPIO7) -> DRV8833 nSLEEP (LOW = 1.6 uA silent self-lock)
constexpr uint8_t kPinLimOpen = 8;    // D9 (GPIO8) -> Upper limit switch (active LOW)
constexpr uint8_t kPinLimClosed = 9;  // D10 (GPIO9) -> Lower limit switch (active LOW)
constexpr uint32_t kPwmFreqHz = 25000;
constexpr uint8_t kPwmResBits = 8;

Adafruit_NeoPixel g_pixels(mimosa::kMaxLedCount, mimosa::kPinNeoPixel, NEO_GRB + NEO_KHZ800);
mimosa::MimosaFsm g_fsm(mimosa::ActiveVariant());

uint32_t g_last_tick_ms = 0;
uint32_t g_last_log_ms = 0;

float ReadProximityMm() {
    int raw = analogRead(mimosa::kPinAmbientLight);
    return map(raw, 0, 4095, 80, 600);
}

float ReadAmbientLux() {
    int raw = analogRead(mimosa::kPinAmbientLight);
    return (raw / 4095.0f) * 300.0f;
}

}  // namespace

void setup() {
    Serial.begin(115200);
    delay(200);

    Wire.begin(mimosa::kPinI2cSda, mimosa::kPinI2cScl);

    pinMode(kPinMotSleep, OUTPUT);
    digitalWrite(kPinMotSleep, LOW);  // Start asleep (0 dB, 1.6 uA)
    pinMode(kPinLimOpen, INPUT_PULLUP);
    pinMode(kPinLimClosed, INPUT_PULLUP);

    ledcSetup(0, kPwmFreqHz, kPwmResBits);
    ledcSetup(1, kPwmFreqHz, kPwmResBits);
    ledcAttachPin(kPinMotIn1, 0);
    ledcAttachPin(kPinMotIn2, 1);
    ledcWrite(0, 0);
    ledcWrite(1, 0);

    g_pixels.begin();
    g_pixels.setBrightness(20);
    g_pixels.clear();
    g_pixels.show();

    g_last_tick_ms = millis();
    Serial.printf("{\"event\":\"boot\",\"version\":\"0.4-gear-worm\",\"genome\":\"%s\",\"form\":\"%s\"}\n",
                  mimosa::ActiveVariant().genome_id,
                  mimosa::ActiveVariant().form_family);
}

void loop() {
    const uint32_t now_ms = millis();
    if (now_ms - g_last_tick_ms < 20) {
        return;  // 50 Hz control loop
    }
    const float dt_s = (now_ms - g_last_tick_ms) / 1000.0f;
    g_last_tick_ms = now_ms;

    mimosa::SensorSample sample{
        ReadProximityMm(),
        ReadAmbientLux(),
        digitalRead(kPinLimOpen) == LOW,
        digitalRead(kPinLimClosed) == LOW,
    };
    mimosa::ActuatorCommand cmd = g_fsm.Step(sample, dt_s);

    // Silent ultrasonic 25 kHz DRV8833 drive; sleeps automatically when worm self-locks
    digitalWrite(kPinMotSleep, cmd.motor_nsleep_high ? HIGH : LOW);
    ledcWrite(0, static_cast<uint32_t>(cmd.motor_in1_pwm_pct) * 255 / 100);
    ledcWrite(1, static_cast<uint32_t>(cmd.motor_in2_pwm_pct) * 255 / 100);

    const float breath = 0.85f + 0.15f * sinf(now_ms * 0.002f);
    const uint8_t out_br = static_cast<uint8_t>((cmd.led_brightness_pct * 255 / 100) * breath);
    g_pixels.setBrightness(out_br);
    const uint32_t color = g_pixels.Color(cmd.led_rgb[0], cmd.led_rgb[1], cmd.led_rgb[2]);
    for (uint8_t i = 0; i < mimosa::kMaxLedCount; ++i) {
        g_pixels.setPixelColor(i, color);
    }
    g_pixels.show();

    if (now_ms - g_last_log_ms >= 500) {
        g_last_log_ms = now_ms;
        Serial.printf("{\"t_ms\":%lu,\"state\":%u,\"pos_deg\":%.1f,\"nsleep\":%u,\"in1\":%u,\"in2\":%u,\"br_pct\":%u}\n",
                      static_cast<unsigned long>(now_ms),
                      static_cast<unsigned>(cmd.state),
                      cmd.servo_deg,
                      cmd.motor_nsleep_high ? 1u : 0u,
                      cmd.motor_in1_pwm_pct,
                      cmd.motor_in2_pwm_pct,
                      cmd.led_brightness_pct);
    }
}

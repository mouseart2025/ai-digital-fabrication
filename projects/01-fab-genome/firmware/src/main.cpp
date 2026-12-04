#include <Arduino.h>
#include <Wire.h>
#include <ESP32Servo.h>
#include <Adafruit_NeoPixel.h>
#include "genome_config.h"
#include "mimosa_fsm.h"

namespace {

Servo g_servo;
Adafruit_NeoPixel g_pixels(mimosa::kMaxLedCount, mimosa::kPinNeoPixel, NEO_GRB + NEO_KHZ800);
mimosa::MimosaFsm g_fsm(mimosa::ActiveVariant());

uint32_t g_last_tick_ms = 0;
uint32_t g_last_log_ms = 0;

// Hardware abstraction: replace with VL53L0X driver read once Grove ToF is wired
float ReadProximityMm() {
    // Fallback analog simulation hook for Wokwi / bench bring-up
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
    g_servo.setPeriodHertz(50);
    g_servo.attach(mimosa::kPinServoPwm, 500, 2400);

    g_pixels.begin();
    g_pixels.setBrightness(20);
    g_pixels.clear();
    g_pixels.show();

    g_last_tick_ms = millis();
    Serial.printf("{\"event\":\"boot\",\"genome\":\"%s\",\"form\":\"%s\"}\n",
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

    mimosa::SensorSample sample{ReadProximityMm(), ReadAmbientLux()};
    mimosa::ActuatorCommand cmd = g_fsm.Step(sample, dt_s);

    g_servo.write(static_cast<int>(cmd.servo_deg));

    // Gentle breathing modulation on LED brightness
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
        Serial.printf("{\"t_ms\":%lu,\"state\":%u,\"dist_mm\":%.1f,\"lux\":%.1f,\"servo_deg\":%.1f,\"br_pct\":%u}\n",
                      static_cast<unsigned long>(now_ms),
                      static_cast<unsigned>(cmd.state),
                      sample.distance_mm,
                      sample.ambient_lux,
                      cmd.servo_deg,
                      cmd.led_brightness_pct);
    }
}

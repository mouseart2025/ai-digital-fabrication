#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include <Adafruit_VL53L0X.h>
#include <math.h>
#include "genome_config.h"
#include "mimosa_fsm.h"

#ifdef DRIVE_ROUTE_A
#include <ESP32Servo.h>
#endif

namespace {

// v0.9.3 Pin Map verified 1-to-1 against KiCad 9.0.6 PCBs (mimosa-base & mimosa-base-servo):
//   D0 (GPIO1)  -> LUX_A0 (Grove Light Sensor, J_ANA.1)
//   D1 (GPIO2)  -> Route B: MOT_IN1 (DRV8833 AIN1) | Route A: SERVO_PWM (J_SERVO.1)
//   D2 (GPIO3)  -> Route B: MOT_IN2 (DRV8833 AIN2) | Route A: NC
//   D3 (GPIO4)  -> LED_DIN (via 330R R4 -> J_LED.1 WS2812B)
//   D4 (GPIO5)  -> I2C_SDA (J_I2C.2 VL53L0X ToF)
//   D5 (GPIO6)  -> I2C_SCL (J_I2C.1 VL53L0X ToF)
//   D8 (GPIO7)  -> Route B: MOT_SLEEP (DRV8833 nSLEEP, LOW = 1.6 uA silent self-lock)
//   D9 (GPIO8)  -> Route B: LIM_OPEN (J_LIM.3, active LOW)
//   D10 (GPIO9) -> Route B: LIM_CLOSED (J_LIM.2, active LOW)

#ifdef DRIVE_ROUTE_A
constexpr uint8_t kPinServoPwmRouteA = 2;  // XIAO D1 (GPIO2) -> J_SERVO Pin 1
constexpr uint32_t kServoDetachIdleMs = 350;
Servo g_servo;
bool g_servo_attached = false;
float g_last_servo_deg = -999.0f;
uint32_t g_servo_idle_since_ms = 0;
#else
constexpr uint8_t kPinMotIn1 = 2;     // XIAO D1 (GPIO2) -> DRV8833 AIN1 (25 kHz ultrasonic LEDC PWM)
constexpr uint8_t kPinMotIn2 = 3;     // XIAO D2 (GPIO3) -> DRV8833 AIN2 (25 kHz ultrasonic LEDC PWM)
constexpr uint8_t kPinMotSleep = 7;   // XIAO D8 (GPIO7) -> DRV8833 nSLEEP (LOW = 1.6 uA silent self-lock)
constexpr uint8_t kPinLimOpen = 8;    // XIAO D9 (GPIO8) -> Upper limit switch (active LOW)
constexpr uint8_t kPinLimClosed = 9;  // XIAO D10 (GPIO9) -> Lower limit switch (active LOW)
constexpr uint32_t kPwmFreqHz = 25000;
constexpr uint8_t kPwmResBits = 8;
#endif

Adafruit_NeoPixel g_pixels(mimosa::kMaxLedCount, mimosa::kPinNeoPixel, NEO_GRB + NEO_KHZ800);
Adafruit_VL53L0X g_tof;
bool g_tof_ready = false;
float g_last_valid_dist_mm = 500.0f;

mimosa::MimosaFsm g_fsm(mimosa::ActiveVariant());
uint32_t g_last_tick_ms = 0;
uint32_t g_last_log_ms = 0;

float ReadProximityMm() {
    if (!g_tof_ready) {
        return 500.0f;  // Safe far-field default if ToF is disconnected during bench bring-up
    }
    VL53L0X_RangingMeasurementData_t measure;
    g_tof.rangingTest(&measure, false);
    if (measure.RangeStatus != 4 && measure.RangeMilliMeter >= 30 && measure.RangeMilliMeter <= 1200) {
        // Light exponential smoothing to reject single-frame IR spikes through smoked acrylic window
        g_last_valid_dist_mm = 0.65f * g_last_valid_dist_mm + 0.35f * static_cast<float>(measure.RangeMilliMeter);
    } else {
        // Out of range -> gently drift toward far-field idle (600 mm)
        g_last_valid_dist_mm = 0.85f * g_last_valid_dist_mm + 0.15f * 600.0f;
    }
    return g_last_valid_dist_mm;
}

float ReadAmbientLux() {
    const int raw = analogRead(mimosa::kPinAmbientLight);
    return (raw / 4095.0f) * 300.0f;
}

#ifdef DRIVE_ROUTE_A
void DriveRouteAServo(float target_deg, uint32_t now_ms) {
    const float clamped = fmaxf(mimosa::kMinServoDeg, fminf(mimosa::kMaxServoDeg, target_deg));
    if (fabsf(clamped - g_last_servo_deg) > 0.4f) {
        if (!g_servo_attached) {
            g_servo.setPeriodHertz(50);
            g_servo.attach(kPinServoPwmRouteA, 500, 2400);
            g_servo_attached = true;
        }
        g_servo.write(static_cast<int>(lroundf(clamped)));
        g_last_servo_deg = clamped;
        g_servo_idle_since_ms = now_ms;
    } else if (g_servo_attached && (now_ms - g_servo_idle_since_ms) >= kServoDetachIdleMs) {
        // Cut PWM pulses once settled -> 0 dB silent idle, zero servo buzz
        g_servo.detach();
        g_servo_attached = false;
    }
}
#endif

}  // namespace

void setup() {
    Serial.begin(115200);
    delay(200);

    Wire.begin(mimosa::kPinI2cSda, mimosa::kPinI2cScl);
    g_tof_ready = g_tof.begin(0x29, false, &Wire);
    if (!g_tof_ready) {
        Serial.println("{\"event\":\"warn\",\"msg\":\"VL53L0X not detected on I2C 0x29; running in safe far-field fallback\"}");
    }

#ifdef DRIVE_ROUTE_A
    g_servo_attached = false;
    g_servo_idle_since_ms = millis();
    const char* route_str = "route-a-grove-servo";
#else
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
    const char* route_str = "route-b-n20-drv8833";
#endif

    g_pixels.begin();
    g_pixels.setBrightness(20);
    g_pixels.clear();
    g_pixels.show();

    g_last_tick_ms = millis();
    Serial.printf("{\"event\":\"boot\",\"version\":\"0.9.3\",\"route\":\"%s\",\"tof_ok\":%s,\"genome\":\"%s\",\"form\":\"%s\"}\n",
                  route_str,
                  g_tof_ready ? "true" : "false",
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

    const float dist_mm = ReadProximityMm();
    const float lux = ReadAmbientLux();

#ifdef DRIVE_ROUTE_A
    mimosa::SensorSample sample{dist_mm, lux, false, false};
    mimosa::ActuatorCommand cmd = g_fsm.Step(sample, dt_s);
    DriveRouteAServo(cmd.servo_deg, now_ms);
#else
    mimosa::SensorSample sample{
        dist_mm,
        lux,
        digitalRead(kPinLimOpen) == LOW,
        digitalRead(kPinLimClosed) == LOW,
    };
    mimosa::ActuatorCommand cmd = g_fsm.Step(sample, dt_s);

    // Silent ultrasonic 25 kHz DRV8833 drive; sleeps automatically when worm self-locks
    digitalWrite(kPinMotSleep, cmd.motor_nsleep_high ? HIGH : LOW);
    ledcWrite(0, static_cast<uint32_t>(cmd.motor_in1_pwm_pct) * 255 / 100);
    ledcWrite(1, static_cast<uint32_t>(cmd.motor_in2_pwm_pct) * 255 / 100);
#endif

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
#ifdef DRIVE_ROUTE_A
        Serial.printf("{\"t_ms\":%lu,\"route\":\"A\",\"dist_mm\":%.0f,\"lux\":%.0f,\"state\":%u,\"servo_deg\":%.1f,\"attached\":%u,\"br_pct\":%u}\n",
                      static_cast<unsigned long>(now_ms), dist_mm, lux,
                      static_cast<unsigned>(cmd.state), cmd.servo_deg,
                      g_servo_attached ? 1u : 0u, cmd.led_brightness_pct);
#else
        Serial.printf("{\"t_ms\":%lu,\"route\":\"B\",\"dist_mm\":%.0f,\"lux\":%.0f,\"state\":%u,\"pos_deg\":%.1f,\"nsleep\":%u,\"in1\":%u,\"in2\":%u,\"br_pct\":%u}\n",
                      static_cast<unsigned long>(now_ms), dist_mm, lux,
                      static_cast<unsigned>(cmd.state), cmd.servo_deg,
                      cmd.motor_nsleep_high ? 1u : 0u,
                      cmd.motor_in1_pwm_pct, cmd.motor_in2_pwm_pct,
                      cmd.led_brightness_pct);
#endif
    }
}

#pragma once
// Platform-independent 4-state hysteresis FSM for Mechanical Mimosa.
// Shared between ESP32-S3 firmware and native host active-stimulus unit tests.

#include <algorithm>
#include <cmath>
#include <stdint.h>
#include "genome_config.h"

namespace mimosa {

enum class StateId : uint8_t {
    Dormant = 0,
    Observing = 1,
    Shy = 2,
    Blooming = 3,
};

struct SensorSample {
    float distance_mm;   // From Grove ToF (e.g., VL53L0X)
    float ambient_lux;   // From Grove ambient light sensor
};

struct ActuatorCommand {
    float servo_deg;
    uint8_t led_brightness_pct;
    uint8_t led_rgb[3];
    StateId state;
};

class MimosaFsm {
public:
    explicit MimosaFsm(const VariantProfile& profile, float shy_dist_mm = 220.0f, float bloom_max_mm = 450.0f)
        : profile_(profile),
          shy_dist_mm_(shy_dist_mm),
          bloom_max_mm_(bloom_max_mm),
          state_(StateId::Dormant),
          current_deg_(ClampAngle(profile.states[0].servo_target_deg)),
          state_elapsed_s_(0.0f),
          dwell_s_(0.0f),
          bright_s_(0.0f),
          dark_s_(0.0f),
          clear_s_(0.0f) {}

    ActuatorCommand Step(const SensorSample& in, float dt_s) {
        state_elapsed_s_ += dt_s;

        // Track sustained condition durations (true input hysteresis, not raw state age)
        if (in.distance_mm >= shy_dist_mm_ && in.distance_mm <= bloom_max_mm_) {
            dwell_s_ += dt_s;
        } else {
            dwell_s_ = 0.0f;
        }

        if (in.ambient_lux > 60.0f) {
            bright_s_ += dt_s;
        } else {
            bright_s_ = 0.0f;
        }

        if (in.ambient_lux < 30.0f) {
            dark_s_ += dt_s;
        } else {
            dark_s_ = 0.0f;
        }

        if (in.distance_mm >= shy_dist_mm_) {
            clear_s_ += dt_s;
        } else {
            clear_s_ = 0.0f;
        }

        // State transitions with true input-duration hysteresis & non-monotonic shyness
        switch (state_) {
            case StateId::Dormant:
                if (bright_s_ >= profile_.hysteresis_s) {
                    TransitionTo(StateId::Observing);
                }
                break;

            case StateId::Observing:
                if (in.distance_mm < shy_dist_mm_ && state_elapsed_s_ >= 0.5f) {
                    TransitionTo(StateId::Shy);
                } else if (dwell_s_ >= profile_.hysteresis_s + 1.5f) {
                    TransitionTo(StateId::Blooming);
                } else if (dark_s_ >= 8.0f) {
                    TransitionTo(StateId::Dormant);
                }
                break;

            case StateId::Shy:
                // Must stay clear for half of recovery_time_s before relaxing
                if (clear_s_ >= (profile_.recovery_time_s * 0.5f)) {
                    TransitionTo(StateId::Observing);
                }
                break;

            case StateId::Blooming:
                if (in.distance_mm < shy_dist_mm_ * 0.85f) {
                    TransitionTo(StateId::Shy);
                } else if (dark_s_ >= 8.0f) {
                    TransitionTo(StateId::Dormant);
                }
                break;
        }

        // Rate-limited smooth servo interpolation clamped to Platform safety limits
        const StateParams& target = profile_.states[static_cast<uint8_t>(state_)];
        const float clamped_target = ClampAngle(target.servo_target_deg);
        const float clamped_speed = std::min(target.servo_speed_deg_per_s, kMaxServoSpeedDegPerS);
        const float max_step = clamped_speed * dt_s;
        const float delta = clamped_target - current_deg_;

        if (std::fabs(delta) <= max_step) {
            current_deg_ = clamped_target;
        } else {
            current_deg_ += (delta > 0.0f ? max_step : -max_step);
        }
        current_deg_ = ClampAngle(current_deg_);

        ActuatorCommand cmd{};
        cmd.servo_deg = current_deg_;
        cmd.led_brightness_pct = std::min(target.led_brightness_pct, kMaxLedBrightnessPct);
        cmd.led_rgb[0] = target.led_rgb[0];
        cmd.led_rgb[1] = target.led_rgb[1];
        cmd.led_rgb[2] = target.led_rgb[2];
        cmd.state = state_;
        return cmd;
    }

    StateId state() const { return state_; }
    float current_deg() const { return current_deg_; }

private:
    static float ClampAngle(float deg) {
        return std::max(kMinServoDeg, std::min(kMaxServoDeg, deg));
    }

    void TransitionTo(StateId next) {
        if (next != state_) {
            state_ = next;
            state_elapsed_s_ = 0.0f;
            dwell_s_ = 0.0f;
            bright_s_ = 0.0f;
            clear_s_ = 0.0f;
        }
    }

    const VariantProfile& profile_;
    float shy_dist_mm_;
    float bloom_max_mm_;
    StateId state_;
    float current_deg_;
    float state_elapsed_s_;
    float dwell_s_;
    float bright_s_;
    float dark_s_;
    float clear_s_;
};

}  // namespace mimosa

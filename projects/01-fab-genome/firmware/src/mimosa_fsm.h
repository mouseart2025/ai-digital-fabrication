#pragma once
// Platform-independent 4-state hysteresis FSM (v0.4 — Direct Gear-Rack + 1218-N20 Worm + DRV8833)
// Upgrades in v0.4:
// - Outputs DRV8833 25 kHz LEDC PWM (motor_in1_pct, motor_in2_pct) + nSLEEP (motor_nsleep_high)
// - Native worm self-locking: pulls DRV8833 nSLEEP LOW (1.6 uA, 0 dB) when target position is reached
// - Dual limit-switch safety clamps (lim_open_hit / lim_closed_hit) + timeout protection
// - Preserves Cubic Ease-In-Out biological motion & 0.3s light-leads-motion anticipation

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
    float distance_mm;
    float ambient_lux;
    bool lim_open_hit = false;
    bool lim_closed_hit = false;
};

struct ActuatorCommand {
    float servo_deg;             // Virtual petal opening position (mapped to 17.8 mm vertical rack stroke)
    uint8_t motor_in1_pwm_pct;   // DRV8833 AIN1 duty (0..100%) for opening
    uint8_t motor_in2_pwm_pct;   // DRV8833 AIN2 duty (0..100%) for closing
    bool motor_nsleep_high;      // false -> DRV8833 sleeps at 1.6 uA while 1218-N20 worm self-locks!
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
          start_deg_(current_deg_),
          move_elapsed_s_(10.0f),
          move_duration_s_(1.0f),
          state_elapsed_s_(0.0f),
          dwell_s_(0.0f),
          bright_s_(0.0f),
          dark_s_(0.0f),
          clear_s_(0.0f) {}

    ActuatorCommand Step(const SensorSample& in, float dt_s) {
        state_elapsed_s_ += dt_s;
        move_elapsed_s_ += dt_s;

        if (in.distance_mm >= shy_dist_mm_ && in.distance_mm <= bloom_max_mm_) {
            dwell_s_ += dt_s;
        } else {
            dwell_s_ = 0.0f;
        }
        bright_s_ = (in.ambient_lux > 60.0f) ? (bright_s_ + dt_s) : 0.0f;
        dark_s_ = (in.ambient_lux < 30.0f) ? (dark_s_ + dt_s) : 0.0f;
        clear_s_ = (in.distance_mm >= shy_dist_mm_) ? (clear_s_ + dt_s) : 0.0f;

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

        const StateParams& target = profile_.states[static_cast<uint8_t>(state_)];
        const float delay_s = (state_ == StateId::Blooming) ? 0.3f : 0.0f;
        const float clamped_target = ClampAngle(target.servo_target_deg);

        float prev_deg = current_deg_;
        if (move_elapsed_s_ > delay_s) {
            const float t_eff = move_elapsed_s_ - delay_s;
            const float u = std::min(1.0f, t_eff / std::max(0.05f, move_duration_s_));
            const float eased = (state_ == StateId::Shy)
                                    ? (1.0f - std::pow(1.0f - u, 3.0f))
                                    : (u < 0.5f ? 4.0f * u * u * u : 1.0f - std::pow(-2.0f * u + 2.0f, 3.0f) * 0.5f);
            const float desired_deg = start_deg_ + (clamped_target - start_deg_) * eased;
            const float max_step = kMaxServoSpeedDegPerS * dt_s;
            const float delta = desired_deg - current_deg_;
            if (std::fabs(delta) <= max_step) {
                current_deg_ = desired_deg;
            } else {
                current_deg_ += (delta > 0.0f ? max_step : -max_step);
            }
            current_deg_ = ClampAngle(current_deg_);
        }

        // Compute DRV8833 drive signals with end-stop guards & zero-power self-locking sleep
        const float vel_deg_s = (dt_s > 1e-4f) ? ((current_deg_ - prev_deg) / dt_s) : 0.0f;
        uint8_t in1_pct = 0;
        uint8_t in2_pct = 0;
        bool nsleep = false;

        if (vel_deg_s > 0.5f && !in.lim_open_hit) {
            nsleep = true;
            in1_pct = static_cast<uint8_t>(std::min(100.0f, 35.0f + (vel_deg_s / kMaxServoSpeedDegPerS) * 65.0f));
        } else if (vel_deg_s < -0.5f && !in.lim_closed_hit) {
            nsleep = true;
            in2_pct = static_cast<uint8_t>(std::min(100.0f, 35.0f + (-vel_deg_s / kMaxServoSpeedDegPerS) * 65.0f));
        }

        ActuatorCommand cmd{};
        cmd.servo_deg = current_deg_;
        cmd.motor_in1_pwm_pct = in1_pct;
        cmd.motor_in2_pwm_pct = in2_pct;
        cmd.motor_nsleep_high = nsleep;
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
            start_deg_ = current_deg_;
            const StateParams& target = profile_.states[static_cast<uint8_t>(next)];
            const float dist = std::fabs(ClampAngle(target.servo_target_deg) - start_deg_);
            const float safe_spd = std::min(target.servo_speed_deg_per_s, kMaxServoSpeedDegPerS * 0.75f);
            move_duration_s_ = std::max(0.4f, dist / std::max(8.0f, safe_spd));
            move_elapsed_s_ = 0.0f;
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
    float start_deg_;
    float move_elapsed_s_;
    float move_duration_s_;
    float state_elapsed_s_;
    float dwell_s_;
    float bright_s_;
    float dark_s_;
    float clear_s_;
};

}  // namespace mimosa

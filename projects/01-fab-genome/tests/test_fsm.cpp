#include <cassert>
#include <cmath>
#include <cstdio>
#include "genome_config.h"
#include "mimosa_fsm.h"

using namespace mimosa;

namespace {

void RunActiveStimulusScenario(const VariantProfile& profile, float shy_mm, float bloom_max_mm) {
    MimosaFsm fsm(profile, shy_mm, bloom_max_mm);
    const float dt = 0.1f;  // 10 Hz simulated step
    bool visited[4] = {true, false, false, false};

    auto step_for = [&](float seconds, float dist_mm, float lux, bool lim_open = false, bool lim_closed = false) -> ActuatorCommand {
        ActuatorCommand last{};
        int steps = static_cast<int>(seconds / dt);
        float prev_deg = fsm.current_deg();
        for (int i = 0; i < steps; ++i) {
            last = fsm.Step(SensorSample{dist_mm, lux, lim_open, lim_closed}, dt);
            visited[static_cast<int>(last.state)] = true;
            assert(last.servo_deg >= kMinServoDeg - 0.01f && last.servo_deg <= kMaxServoDeg + 0.01f);
            assert(last.led_brightness_pct <= kMaxLedBrightnessPct);
            const float inst_speed = std::fabs(last.servo_deg - prev_deg) / dt;
            assert(inst_speed <= kMaxServoSpeedDegPerS + 0.5f);
            // Never drive both H-bridge inputs simultaneously
            assert(!(last.motor_in1_pwm_pct > 0 && last.motor_in2_pwm_pct > 0));
            prev_deg = last.servo_deg;
        }
        return last;
    };

    // 1. Dormant in dark room -> DRV8833 MUST be asleep (0 dB, 1.6 uA self-locking idle!)
    auto c0 = step_for(2.0f, 600.0f, 10.0f);
    assert(c0.state == StateId::Dormant);
    assert(!c0.motor_nsleep_high && c0.motor_in1_pwm_pct == 0 && c0.motor_in2_pwm_pct == 0);

    // 2. Ambient light rises -> hysteresis then Observing
    auto c1_early = step_for(0.5f, 600.0f, 120.0f);
    assert(c1_early.state == StateId::Dormant);
    auto c1 = step_for(3.0f, 600.0f, 120.0f);
    assert(c1.state == StateId::Observing);

    // 3. Sudden close hand -> Shy & folds inward
    auto c2 = step_for(2.0f, 120.0f, 120.0f);
    assert(c2.state == StateId::Shy);
    assert(c2.servo_deg < c1.servo_deg);

    // 4. Recovery -> Observing -> Blooming
    auto c3_hold = step_for(1.0f, 300.0f, 120.0f);
    assert(c3_hold.state == StateId::Shy);
    auto c3 = step_for(profile.recovery_time_s * 0.6f, 300.0f, 120.0f);
    assert(c3.state == StateId::Observing);
    auto c4 = step_for(6.0f, 300.0f, 120.0f);
    assert(c4.state == StateId::Blooming);
    assert(c4.servo_deg > c3.servo_deg);
    // Once bloomed and settled, DRV8833 sleeps while 1218-N20 worm self-locks
    assert(!c4.motor_nsleep_high);

    // 5. Limit switch safety test: pressing lim_open must immediately cut opening PWM
    auto c_lim = step_for(0.2f, 300.0f, 120.0f, true, false);
    assert(c_lim.motor_in1_pwm_pct == 0);

    // 6. Dark room -> Dormant
    auto c5 = step_for(16.5f, 600.0f, 10.0f);
    assert(c5.state == StateId::Dormant);
    assert(!c5.motor_nsleep_high);

    for (int i = 0; i < 4; ++i) {
        assert(visited[i]);
    }
    std::printf("[FSM-TEST v0.4] PASS %-18s | bloom=%.1f | shy=%.1f | idle_sleep=OK | limit_guard=OK\n",
                profile.genome_id, c4.servo_deg, c2.servo_deg);
}

}  // namespace

int main() {
    RunActiveStimulusScenario(kVariantBirchMimosa, 220.0f, 450.0f);
    RunActiveStimulusScenario(kVariantOrigamiLotus, 180.0f, 480.0f);
    assert(kVariantOrigamiLotus.states[3].servo_target_deg > kVariantBirchMimosa.states[3].servo_target_deg);
    std::printf("[FSM-TEST v0.4] ALL DRV8833 SELF-LOCK & SAFETY INVARIANTS PASSED.\n");
    return 0;
}

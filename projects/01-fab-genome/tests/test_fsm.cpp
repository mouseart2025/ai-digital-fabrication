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

    auto step_for = [&](float seconds, float dist_mm, float lux) -> ActuatorCommand {
        ActuatorCommand last{};
        int steps = static_cast<int>(seconds / dt);
        float prev_deg = fsm.current_deg();
        for (int i = 0; i < steps; ++i) {
            last = fsm.Step(SensorSample{dist_mm, lux}, dt);
            visited[static_cast<int>(last.state)] = true;
            // Safety invariants on EVERY tick
            assert(last.servo_deg >= kMinServoDeg - 0.01f && last.servo_deg <= kMaxServoDeg + 0.01f);
            assert(last.led_brightness_pct <= kMaxLedBrightnessPct);
            const float inst_speed = std::fabs(last.servo_deg - prev_deg) / dt;
            assert(inst_speed <= kMaxServoSpeedDegPerS + 0.5f);
            prev_deg = last.servo_deg;
        }
        return last;
    };

    // 1. Start dormant in dark room -> verify stays dormant
    auto c0 = step_for(2.0f, 600.0f, 10.0f);
    assert(c0.state == StateId::Dormant);

    // 2. Ambient light rises -> hysteresis prevents instant flip, then enters Observing
    auto c1_early = step_for(0.5f, 600.0f, 120.0f);
    assert(c1_early.state == StateId::Dormant);  // hysteresis check
    auto c1 = step_for(3.0f, 600.0f, 120.0f);
    assert(c1.state == StateId::Observing);

    // 3. Sudden close hand approach -> flips to Shy & folds inward
    auto c2 = step_for(2.0f, 120.0f, 120.0f);
    assert(c2.state == StateId::Shy);
    assert(c2.servo_deg < c1.servo_deg);  // folded more closed than observing

    // 4. Same moderate input (300mm) right after shy -> stays Shy (hysteresis / recovery)
    auto c3_hold = step_for(1.0f, 300.0f, 120.0f);
    assert(c3_hold.state == StateId::Shy);

    // 5. Patient recovery -> returns to Observing, then sustained dwell -> Blooming
    auto c3 = step_for(profile.recovery_time_s * 0.6f, 300.0f, 120.0f);
    assert(c3.state == StateId::Observing);
    auto c4 = step_for(6.0f, 300.0f, 120.0f);
    assert(c4.state == StateId::Blooming);
    assert(c4.servo_deg > c3.servo_deg);  // opened wider than observing

    // 6. Dark room -> gracefully returns to Dormant
    auto c5 = step_for(9.0f, 600.0f, 10.0f);
    assert(c5.state == StateId::Dormant);

    for (int i = 0; i < 4; ++i) {
        assert(visited[i]);
    }
    std::printf("[FSM-TEST] PASS %-18s | bloom_deg=%.1f | shy_deg=%.1f | recovery=%.1fs\n",
                profile.genome_id, c4.servo_deg, c2.servo_deg, profile.recovery_time_s);
}

}  // namespace

int main() {
    RunActiveStimulusScenario(kVariantBirchMimosa, 220.0f, 450.0f);
    RunActiveStimulusScenario(kVariantOrigamiLotus, 180.0f, 480.0f);
    // Verify the two variants produce distinct blooming angles
    assert(kVariantOrigamiLotus.states[3].servo_target_deg > kVariantBirchMimosa.states[3].servo_target_deg);
    std::printf("[FSM-TEST] ALL ACTIVE-STIMULUS & SAFETY INVARIANTS PASSED.\n");
    return 0;
}

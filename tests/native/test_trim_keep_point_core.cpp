// test_trim_keep_point_core.cpp — FEAT-102 steps 1+2: the keep-near-point side
// rules without Creo.
//
// The decision is pure arithmetic on measured distances; this test fixes the
// sign-to-flag mapping, the tolerance refusal and the flip invariance that the
// live acceptance (tools/test_feat102_trim_keep_point.py) then confirms on a
// real asymmetric plane cut.
#include "trim_keep_point.h"

#include <cmath>
#include <cstdio>
#include <string>

using mechdog::classify_keep_point;
using mechdog::decide_keep_point;
using mechdog::flip_preserves_region;
using mechdog::keep_side_near_point;
using mechdog::KeepPointSide;
using mechdog::projection_is_kept;

static int failures = 0;

static void check(bool condition, const std::string &what) {
    if (!condition) {
        std::fprintf(stderr, "FAIL: %s\n", what.c_str());
        failures++;
    }
}

int main() {
    // 1. Sign -> flag: positive distance is keep_side "one", negative "two".
    check(keep_side_near_point(5.0) == "one", "positive distance keeps side one");
    check(keep_side_near_point(-5.0) == "two", "negative distance keeps side two");
    check(classify_keep_point(1e-3 + 1e-9) == KeepPointSide::Positive,
          "just above tolerance is positive");
    check(classify_keep_point(-(1e-3 + 1e-9)) == KeepPointSide::Negative,
          "just below negative tolerance is negative");

    // 2. Tolerance: at or within tolerance the side is undecided, never a flag.
    check(classify_keep_point(0.0) == KeepPointSide::Undecided, "on the cut line is undecided");
    check(classify_keep_point(1e-3) == KeepPointSide::Undecided, "at tolerance is undecided");
    check(classify_keep_point(-1e-3) == KeepPointSide::Undecided,
          "at negative tolerance is undecided");
    check(classify_keep_point(5e-4) == KeepPointSide::Undecided, "half tolerance is undecided");
    check(keep_side_near_point(0.0).empty(), "undecided returns no flag");
    check(classify_keep_point(std::nan("")) == KeepPointSide::Undecided, "NaN is undecided");
    check(classify_keep_point(5.0, -1.0) == KeepPointSide::Undecided,
          "negative tolerance is undecided");
    const auto decision = decide_keep_point(-2.5);
    check(decision.decided() && decision.side == KeepPointSide::Negative &&
              decision.signed_distance_mm == -2.5 && decision.tolerance_mm == 1e-3,
          "decision carries side, distance and tolerance");

    // 3. Flip invariance: reversing the tool normal flips the flag for the same
    //    point, so both flags name the same physical region; an undecided point
    //    has no region to preserve.
    check(flip_preserves_region(5.0), "flip swaps the flag for a decided point");
    check(!flip_preserves_region(0.0), "flip has nothing to preserve on the cut line");
    check(!flip_preserves_region(5e-4), "flip has nothing to preserve within tolerance");

    // 4. Post-trim check: the projection must be within tolerance of the
    //    retained quilt and inside one of its faces.
    mechdog::KeepPointCheck kept;
    kept.distance_to_result_mm = 0.0;
    kept.projection_on_face = true;
    check(projection_is_kept(kept), "projection on a retained face is kept");
    kept.distance_to_result_mm = 1e-3;
    check(projection_is_kept(kept), "projection at tolerance is kept");
    kept.distance_to_result_mm = 2e-3;
    check(!projection_is_kept(kept), "projection off the retained quilt is not kept");
    kept.distance_to_result_mm = 0.0;
    kept.projection_on_face = false;
    check(!projection_is_kept(kept), "projection outside the face contour is not kept");
    kept.projection_on_face = true;
    kept.distance_to_result_mm = std::nan("");
    check(!projection_is_kept(kept), "NaN distance is not kept");

    if (failures) {
        std::printf("%d check(s) failed\n", failures);
        return 1;
    }
    std::printf("trim_keep_point core: all checks passed\n");
    return 0;
}

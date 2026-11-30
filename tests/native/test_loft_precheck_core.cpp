// FEAT-101 step 3A: compile and run the loft mesh precheck without Creo.
//
// native/loft_precheck.h calls no Pro* function: the caller supplies sampled
// polylines. This test feeds analytic lines and arcs, so the crossing count,
// the per-guide order and the direction consensus are proven before the Toolkit
// adapter (loft_precheck_sdk.h) uses them on a real model. A pass here says
// nothing about a live Creo session.
#include "loft_precheck.h"

#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

namespace {

int failures = 0;

void check(bool condition, const std::string &what) {
    if (!condition) {
        std::printf("FAIL %s\n", what.c_str());
        ++failures;
    }
}

using Point = std::array<double, 3>;
using mechdog_loft_precheck::PairKind;
using mechdog_loft_precheck::Polyline;
using mechdog_loft_precheck::Report;

//: A straight line sampled ``count`` times with a uniform parameter.
std::vector<Point> line(const Point &start, const Point &end, std::size_t count = 33) {
    std::vector<Point> points;
    for (std::size_t i = 0; i < count; ++i) {
        const double t = static_cast<double>(i) / static_cast<double>(count - 1);
        points.push_back({start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t,
                          start[2] + (end[2] - start[2]) * t});
    }
    return points;
}

//: A polyline through ``corners`` sampled by arc length so the parameter runs
//: like a Toolkit evaluation would.
std::vector<Point> path(const std::vector<Point> &corners, std::size_t count = 193) {
    std::vector<double> cumulative{0.0};
    for (std::size_t i = 1; i < corners.size(); ++i) {
        cumulative.push_back(cumulative.back() + mechdog_loft_precheck::distance3(
                                                    corners[i - 1], corners[i]));
    }
    std::vector<Point> points;
    for (std::size_t i = 0; i < count; ++i) {
        const double target = cumulative.back() * static_cast<double>(i) /
                              static_cast<double>(count - 1);
        std::size_t leg = 0;
        while (leg + 2 < cumulative.size() && cumulative[leg + 1] < target)
            ++leg;
        const double span = cumulative[leg + 1] - cumulative[leg];
        const double ratio = span > 0.0 ? (target - cumulative[leg]) / span : 0.0;
        const Point &a = corners[leg];
        const Point &b = corners[leg + 1];
        points.push_back({a[0] + (b[0] - a[0]) * ratio, a[1] + (b[1] - a[1]) * ratio,
                          a[2] + (b[2] - a[2]) * ratio});
    }
    return points;
}

//: Three sections along X at x = 0 / 50 / 100, each a line along Y from -20 to
//: 20 at z = 0. ``offset`` shifts the request positions (a point section keeps
//: slot 0 in the real request); ``scale`` shrinks the whole mesh into another
//: unit (0.04 = the same mesh in inches). Guides are sampled 201 times so the
//: crossings at x = 0 / 40 / 50 / 60 / 100 fall on exact parameters.
std::vector<Polyline> three_sections(std::size_t offset = 0, double scale = 1.0) {
    std::vector<Polyline> sections;
    for (std::size_t k = 0; k < 3; ++k) {
        Polyline section = mechdog_loft_precheck::make_polyline(
            "section", "sec_" + std::to_string(k + 1), offset + k,
            line({50.0 * scale * static_cast<double>(k), -20.0 * scale, 0.0},
                 {50.0 * scale * static_cast<double>(k), 20.0 * scale, 0.0}, 96));
        section.curve_id = 100 + static_cast<int>(k);
        section.feature_id = 10 + static_cast<int>(k);
        sections.push_back(section);
    }
    return sections;
}

Polyline guide(std::size_t request_index, const std::vector<Point> &points, int curve_id) {
    Polyline value = mechdog_loft_precheck::make_polyline(
        "guide", "guide_" + std::to_string(request_index + 1), request_index, points);
    value.curve_id = curve_id;
    value.feature_id = 20 + static_cast<int>(request_index);
    return value;
}

const double TOLERANCE = 0.5;

int count_kind(const Report &report, const std::string &kind) {
    int count = 0;
    for (const auto &finding : report.findings)
        if (finding.kind == kind)
            ++count;
    return count;
}

void clean_mesh_has_no_findings() {
    const auto sections = three_sections();
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1, line({0.0, 15.0, 0.0}, {100.0, 15.0, 0.0}, 201), 301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.ok_pairs == 6, "clean: six crossing pairs");
    check(report.findings.empty(), "clean: no findings");
    check(!report.blocking, "clean: not blocking");
    check(report.suggested_reverse.empty(), "clean: nothing to reverse");
    check(report.orders.size() == 2 && report.orders[0].direction == "forward" &&
              report.orders[1].direction == "forward",
          "clean: both guides forward");
    check(report.orders[0].section_order == std::vector<int>({1, 2, 3}),
          "clean: section order follows the request");
    check(report.orders[0].guide_parameters.size() == 3 &&
              std::abs(report.orders[0].guide_parameters[1] - 0.5) < 1e-9,
          "clean: middle section crossed at t=0.5");
}

void missed_section_names_guide_section_and_gap() {
    const auto sections = three_sections(/*offset=*/1);
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1, line({0.0, 25.0, 0.0}, {100.0, 25.0, 0.0}, 201), 301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.missed_pairs == 3 && report.ok_pairs == 3, "missed: guide 2 misses all three");
    check(report.blocking, "missed: blocking");
    check(report.findings.size() == 3, "missed: three findings");
    const auto &first = report.findings[0];
    check(first.kind == "missed" && first.guide_number == 2 && first.section_number == 2,
          "missed: 1-based numbers keep the point slot");
    check(first.message == "第 2 条导线漏过第 2 个截面（最近距离 5.00 mm）",
          "missed: fixed message, got " + first.message);
    check(first.curve_id == 301 && first.guide_label == "guide_2", "missed: curve identity");
    check(std::abs(first.min_distance - 5.0) < 1e-9, "missed: sampled minimum 5 mm");
    check(!report.orders[1].available, "missed: order unreadable for guide 2");
    check(report.orders[0].direction == "forward", "missed: guide 1 still forward");
    check(count_kind(report, "reversed") == 0, "missed: no consensus against one guide");
}

void double_crossing_counts_both_parameters() {
    auto sections = three_sections();
    //: Section 2 becomes a U: a guide along X crosses both legs (x = 40 and
    //: x = 60) at y = +-15.
    sections[1] = mechdog_loft_precheck::make_polyline(
        "section", "sec_2", 1,
        path({{40.0, -20.0, 0.0}, {40.0, 20.0, 0.0}, {60.0, 20.0, 0.0}, {60.0, -20.0, 0.0}}, 96));
    sections[1].curve_id = 101;
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1, line({0.0, 15.0, 0.0}, {100.0, 15.0, 0.0}, 201), 301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.multi_pairs == 2 && report.ok_pairs == 4, "double: one pair per guide");
    check(report.blocking, "double: blocking");
    const auto &finding = report.findings[1];
    check(finding.kind == "multi_crossing" && finding.guide_number == 2 &&
              finding.section_number == 2,
          "double: names guide 2 and section 2");
    check(finding.message == "第 2 条导线与第 2 个截面相交 2 次（导线参数 t=0.40, 0.60）",
          "double: fixed message, got " + finding.message);
    check(finding.crossings == 2 && finding.guide_t.size() == 2, "double: two crossings");
    check(std::abs(finding.guide_t[0] - 0.4) < 1e-6 && std::abs(finding.guide_t[1] - 0.6) < 1e-6,
          "double: parameters at the two legs");
}

void mixed_order_is_named() {
    const auto sections = three_sections();
    //: The guide visits section 2, then 3, then 1 without touching 2 again.
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1,
              path({{70.0, 0.0, 0.0},
                    {30.0, 0.0, 0.0},
                    {30.0, 30.0, 0.0},
                    {120.0, 30.0, 0.0},
                    {120.0, 0.0, 0.0},
                    {80.0, 0.0, 0.0},
                    {80.0, 30.0, 0.0},
                    {-5.0, 30.0, 0.0},
                    {-5.0, 0.0, 0.0},
                    {5.0, 0.0, 0.0}},
                   193),
              301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.ok_pairs == 6, "mixed: every pair crosses once");
    check(report.orders[1].available && !report.orders[1].consistent &&
              report.orders[1].direction == "mixed",
          "mixed: guide 2 reads as mixed");
    check(report.orders[1].section_order == std::vector<int>({2, 3, 1}), "mixed: order 2,3,1");
    check(report.blocking, "mixed: blocking");
    check(count_kind(report, "mixed") == 1 && count_kind(report, "reversed") == 0,
          "mixed: one mixed finding, no reversed");
    check(report.findings[0].message == "第 2 条导线穿过截面的顺序为 2,3,1，与截面顺序不一致",
          "mixed: fixed message, got " + report.findings[0].message);
    check(report.suggested_reverse.empty(), "mixed: nothing to reverse");
}

void reversed_guide_is_suggested() {
    const auto sections = three_sections();
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1, line({100.0, 15.0, 0.0}, {0.0, 15.0, 0.0}, 201), 301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.ok_pairs == 6, "reversed: every pair crosses once");
    check(report.orders[0].direction == "forward" && report.orders[1].direction == "reverse",
          "reversed: directions read");
    check(report.orders[1].section_order == std::vector<int>({3, 2, 1}), "reversed: order 3,2,1");
    //: FEAT-101 3B: the kernel aligns an opposed guide by itself (measured: the
    //: same face to 0.0 mm), so the finding is a report and never blocks.
    check(!report.blocking, "reversed: reported, never blocking");
    check(count_kind(report, "reversed") == 1, "reversed: one reversed finding");
    const auto &finding = report.findings[0];
    check(!finding.blocking, "reversed: the finding itself is not blocking");
    check(finding.guide_number == 2 && finding.curve_id == 301 && finding.direction == "reverse",
          "reversed: names guide 2");
    check(finding.reference_guide_numbers == std::vector<int>({1}), "reversed: reference guide 1");
    check(finding.message ==
              "第 2 条导线方向（reverse）与第 1 条导线（forward）相反，"
              "不阻断（放样按截面顺序对齐导线）",
          "reversed: fixed message, got " + finding.message);
    check(report.suggested_reverse == std::vector<std::size_t>({1}),
          "reversed: suggested_reverse is the request position");

    //: Both guides drawn from the last section to the first agree with each
    //: other: no minority, nothing to reverse.
    const std::vector<Polyline> both_reversed{
        guide(0, line({100.0, -15.0, 0.0}, {0.0, -15.0, 0.0}, 201), 300),
        guide(1, line({100.0, 15.0, 0.0}, {0.0, 15.0, 0.0}, 201), 301)};
    const Report agreed =
        mechdog_loft_precheck::run(sections, both_reversed, TOLERANCE, "mm", 1.0);
    check(agreed.findings.empty() && !agreed.blocking, "reversed: all-reverse guides agree");

    //: Two against one: the one is the curve to reverse, whichever direction
    //: the majority has.
    const std::vector<Polyline> one_forward{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1, line({100.0, 15.0, 0.0}, {0.0, 15.0, 0.0}, 201), 301),
        guide(2, line({100.0, 5.0, 0.0}, {0.0, 5.0, 0.0}, 201), 302)};
    const Report majority =
        mechdog_loft_precheck::run(sections, one_forward, TOLERANCE, "mm", 1.0);
    check(majority.suggested_reverse == std::vector<std::size_t>({0}),
          "reversed: the forward guide is the minority");
    check(!majority.blocking, "reversed: a minority of one is still a report");
    check(majority.findings[0].message ==
              "第 1 条导线方向（forward）与第 2、3 条导线（reverse）相反，"
              "不阻断（放样按截面顺序对齐导线）",
          "reversed: reference list joins with 、, got " + majority.findings[0].message);
}

void closed_curves_are_reported_not_judged() {
    auto sections = three_sections();
    //: Section 2 is a closed circle: the sampled endpoints coincide.
    std::vector<Point> circle;
    for (std::size_t i = 0; i < 96; ++i) {
        const double angle = 2.0 * 3.141592653589793 * static_cast<double>(i) / 96.0;
        circle.push_back({50.0 + 15.0 * std::cos(angle), 15.0 * std::sin(angle), 0.0});
    }
    sections[1] = mechdog_loft_precheck::make_polyline("section", "sec_2", 1, circle);
    sections[1].closed = true;
    sections[1].closed_reason = "endpoints coincide within tolerance";
    sections[1].curve_id = 101;
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1, line({0.0, 15.0, 0.0}, {100.0, 15.0, 0.0}, 201), 301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.unchecked_pairs == 2 && report.ok_pairs == 4, "closed: pairs with it unchecked");
    check(report.closed_unchecked.size() == 1 && report.closed_unchecked[0].role == "section" &&
              report.closed_unchecked[0].number == 2 && report.closed_unchecked[0].curve_id == 101,
          "closed: the closed section is listed");
    check(report.findings.empty() && !report.blocking, "closed: reported, never blocking");
    check(!report.orders[0].available && !report.orders[1].available,
          "closed: no direction read through a closed section");
    check(report.pair_kinds[0][1] == PairKind::closed_unchecked, "closed: pair kind");
}

void refinement_can_add_one_grazing_crossing() {
    auto sections = three_sections();
    //: 0.7 mm beyond the section end: the polyline sees no crossing; the
    //: caller's refinement measures 0.4 and adds one grazing crossing.
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300),
        guide(1, line({0.0, 20.7, 0.0}, {100.0, 20.7, 0.0}, 201), 301)};
    const Report raw = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(raw.missed_pairs == 3 && raw.findings[0].message ==
                                      "第 2 条导线漏过第 1 个截面（最近距离 0.70 mm）",
          "grazing: polyline alone reports the near miss, got " + raw.findings[0].message);
    const Report refined = mechdog_loft_precheck::run(
        sections, guides, TOLERANCE, "mm", 1.0,
        [](std::size_t, std::size_t, mechdog_loft_precheck::PairMeasurement &measurement) {
            if (!measurement.hits.empty() || !(measurement.min_distance < 0.8))
                return;
            mechdog_loft_precheck::Crossing crossing;
            crossing.guide_t = measurement.min_guide_t;
            crossing.section_t = measurement.min_section_t;
            crossing.guide_point = measurement.min_guide_point;
            crossing.section_point = measurement.min_section_point;
            crossing.distance = measurement.min_distance;
            crossing.grazing = true;
            measurement.hits.push_back(crossing);
        });
    check(refined.ok_pairs == 6 && refined.findings.empty() && !refined.blocking,
          "grazing: refined pair counts once and passes");
    check(refined.pairs[3].hits.size() == 1 && refined.pairs[3].hits[0].grazing,
          "grazing: guide 2 / section 1 is the grazing hit (pairs are guide-major)");
    check(refined.orders[1].direction == "forward", "grazing: order readable");
}

void unit_scale_prints_millimetres() {
    //: Native units are inches on this host: the same mesh at scale 0.04, so
    //: the 5 mm near miss is 0.2 in = 5.08 mm and tolerance 0.5 mm is ~0.02 in.
    const auto sections = three_sections(/*offset=*/0, /*scale=*/0.04);
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -0.6, 0.0}, {4.0, -0.6, 0.0}, 201), 300),
        guide(1, line({0.0, 1.0, 0.0}, {4.0, 1.0, 0.0}, 201), 301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, 0.02, "mm", 25.4);
    check(report.missed_pairs == 3, "scale: guide 2 misses in native units");
    check(report.findings[0].message == "第 2 条导线漏过第 1 个截面（最近距离 5.08 mm）",
          "scale: message prints millimetres, got " + report.findings[0].message);
}

void unsampled_curve_is_unverified_not_missed() {
    auto sections = three_sections();
    Polyline broken = guide(1, {}, 301);
    broken.unverified_reason = "ProCurveXyzdataEval returned -1";
    broken.raw_code = -1;
    const std::vector<Polyline> guides{
        guide(0, line({0.0, -15.0, 0.0}, {100.0, -15.0, 0.0}, 201), 300), broken};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.unverified_pairs == 3 && report.ok_pairs == 3, "unverified: three pairs");
    check(report.findings.empty() && !report.blocking, "unverified: never a miss, never blocking");
    check(report.unverified.size() == 1 && report.unverified[0].number == 2 &&
              report.unverified[0].raw_code == -1,
          "unverified: the curve is listed with its raw code");
}

//: The live FEAT-101 3A geometry at the adapter's own sample counts: three
//: 40 mm sections along X at z = 0 / 20 / 40 (96 samples) and guides along Z
//: (192 samples, 0.21 mm apart) that touch every section at an END point, with
//: the 0.5 mm tolerance spanning 2.4 spacings on either side of each touch.
std::vector<Polyline> live_sections() {
    std::vector<Polyline> sections;
    for (std::size_t k = 0; k < 3; ++k) {
        Polyline section = mechdog_loft_precheck::make_polyline(
            "section", "sec_" + std::to_string(k + 1), k,
            line({0.0, 0.0, 20.0 * static_cast<double>(k)}, {40.0, 0.0, 20.0 * static_cast<double>(k)},
                 96));
        section.curve_id = 100 + static_cast<int>(k);
        sections.push_back(section);
    }
    return sections;
}

//: The loop guide of the live multi-crossing group: a 290 degree arc, centre
//: (20, 0, 20) radius 20, from (20, 0, 0) through (40, 0, 20) and (20, 0, 40)
//: back to (0, 0, 20).
std::vector<Point> loop(std::size_t count = 192) {
    std::vector<Point> points;
    const double pi = 3.141592653589793;
    for (std::size_t i = 0; i < count; ++i) {
        const double angle = (270.0 + 290.0 * static_cast<double>(i) / static_cast<double>(count - 1)) *
                             pi / 180.0;
        points.push_back({20.0 + 20.0 * std::cos(angle), 0.0, 20.0 + 20.0 * std::sin(angle)});
    }
    return points;
}

void fine_samples_keep_one_touch_one_crossing() {
    const auto sections = live_sections();
    const std::vector<Polyline> guides{
        guide(0, line({0.0, 0.0, 0.0}, {0.0, 0.0, 40.0}, 192), 300),
        guide(1, line({40.0, 0.0, 0.0}, {40.0, 0.0, 40.0}, 192), 301)};
    const Report report = mechdog_loft_precheck::run(sections, guides, TOLERANCE, "mm", 1.0);
    check(report.ok_pairs == 6 && report.findings.empty() && !report.blocking,
          "fine: six end-point touches are six crossings, not twelve");
    check(report.orders[0].direction == "forward" && report.orders[1].direction == "forward" &&
              report.orders[0].section_order == std::vector<int>({1, 2, 3}),
          "fine: both guides forward through the end points");
    for (const auto &pair : report.pairs)
        check(pair.hits.size() == 1 && pair.hits[0].distance < 1e-9,
              "fine: each touch keeps its exact closest sample");

    //: Guide 2 loop: section 2 is crossed at x = 40 and again at x = 0.
    const std::vector<Polyline> looping{
        guide(0, line({0.0, 0.0, 0.0}, {0.0, 0.0, 40.0}, 192), 300), guide(1, loop(), 301)};
    const Report twice = mechdog_loft_precheck::run(sections, looping, TOLERANCE, "mm", 1.0);
    std::string loop_counts = "loop counts ok=" + std::to_string(twice.ok_pairs) + " missed=" +
                              std::to_string(twice.missed_pairs) + " multi=" +
                              std::to_string(twice.multi_pairs) + " unverified=" +
                              std::to_string(twice.unverified_pairs) + " findings=" +
                              std::to_string(twice.findings.size());
    for (const auto &finding : twice.findings)
        loop_counts += " [" + finding.message + "]";
    for (const auto &pair : twice.pairs)
        loop_counts += " g" + std::to_string(pair.guide_index + 1) + "s" +
                       std::to_string(pair.section_index + 1) + "=" + std::to_string(pair.hits.size());
    check(twice.ok_pairs == 5 && twice.multi_pairs == 1 && twice.blocking,
          "loop: one pair crosses twice, the rest once (" + loop_counts + ")");
    check(twice.findings.size() == 1 && twice.findings[0].kind == "multi_crossing" &&
              twice.findings[0].guide_number == 2 && twice.findings[0].section_number == 2 &&
              twice.findings[0].crossings == 2,
          "loop: names guide 2 and section 2 with two crossings");
    check(twice.findings[0].message.rfind("第 2 条导线与第 2 个截面相交 2 次", 0) == 0,
          "loop: fixed message, got " + twice.findings[0].message);
    check(std::abs(twice.findings[0].guide_t[0] - 90.0 / 290.0) < 0.01 &&
              std::abs(twice.findings[0].guide_t[1] - 270.0 / 290.0) < 0.01,
          "loop: parameters follow the arc length");

    //: Guide 2 moved 15 mm past the section ends.
    const std::vector<Polyline> apart{
        guide(0, line({0.0, 0.0, 0.0}, {0.0, 0.0, 40.0}, 192), 300),
        guide(1, line({55.0, 0.0, 0.0}, {55.0, 0.0, 40.0}, 192), 301)};
    const Report missed = mechdog_loft_precheck::run(sections, apart, TOLERANCE, "mm", 1.0);
    check(missed.missed_pairs == 3 && missed.ok_pairs == 3 && missed.findings.size() == 3,
          "apart: guide 2 misses all three sections");
    check(missed.findings[0].message == "第 2 条导线漏过第 1 个截面（最近距离 15.00 mm）",
          "apart: fixed message, got " + missed.findings[0].message);

    //: Guide 2 drawn from the last section to the first.
    const std::vector<Polyline> backwards{
        guide(0, line({0.0, 0.0, 0.0}, {0.0, 0.0, 40.0}, 192), 300),
        guide(1, line({40.0, 0.0, 40.0}, {40.0, 0.0, 0.0}, 192), 301)};
    const Report reversed = mechdog_loft_precheck::run(sections, backwards, TOLERANCE, "mm", 1.0);
    check(reversed.ok_pairs == 6 && count_kind(reversed, "reversed") == 1 &&
              reversed.suggested_reverse == std::vector<std::size_t>({1}),
          "backwards: guide 2 is the one to reverse");
}

} // namespace

int main() {
    clean_mesh_has_no_findings();
    missed_section_names_guide_section_and_gap();
    double_crossing_counts_both_parameters();
    mixed_order_is_named();
    reversed_guide_is_suggested();
    closed_curves_are_reported_not_judged();
    refinement_can_add_one_grazing_crossing();
    unit_scale_prints_millimetres();
    unsampled_curve_is_unverified_not_missed();
    fine_samples_keep_one_touch_one_crossing();
    if (failures == 0)
        std::printf("loft precheck core: all checks passed\n");
    else
        std::printf("loft precheck core: %d failure(s)\n", failures);
    return failures == 0 ? 0 : 1;
}

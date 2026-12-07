#include "assembly_pose.h"
#include "constraint_names.h"
#include "geometry_diagnostics.h"
#include "flange_profile.h"
#include <iomanip>
#include <sstream>

// Native feature families added for version 0.21. Included after generic helpers.
static J component_sources = J::object();
static std::map<int, J> component_aliases_in_flight;
static ProElement get_path(ProElement root, const J &ids) {
    std::vector<ProElempathItem> items;
    for (auto id : ids) {
        ProElempathItem i = {};
        i.type = PRO_ELEM_PATH_ITEM_TYPE_ID;
        i.path_item.elem_id = (ProElemId)id.get<int>();
        items.push_back(i);
    }
    ProElempath p;
    CK(ProElempathAlloc(&p));
    CK(ProElempathDataSet(p, items.data(), (int)items.size()));
    ProElement e;
    CK(ProElemtreeElementGet(root, p, &e));
    ProElempathFree(&p);
    return e;
}
static J sketch_curve_refs(const J &value) {
    if (value.is_array())
        return value;
    ProFeature f = feature(value);
    J ids = J::array();
    CK(ProFeatureGeomitemVisit(&f, PRO_CURVE, collect_geom_ids, nullptr, &ids));
    J refs = J::array();
    for (auto id : ids)
        refs.push_back({{"kind", "curve"}, {"id", id["id"]}});
    if (refs.empty())
        throw std::runtime_error("Selected sketch has no native trajectory curves");
    return refs;
}
// BUG-116 (0.19.3 feedback): a shared resolve() error named neither the
// parameter nor the value, so a draft with both surfaces[] and neutral_plane
// could only be diagnosed by replacing one reference at a time. Attribute the
// failure to the field that carried the reference.
static ProSelection resolve_field(const J &reference, const char *field) {
    try {
        return resolve(reference);
    } catch (const std::exception &error) {
        J value = reference;
        throw std::runtime_error(std::string("failed_reference field=") + field +
                                 " value=" + value.dump() + " detail=" + error.what());
    }
}
static void surface_collection(ProElement element, const J &refs) {
    ProCollection coll;
    CK(ProSrfcollectionAlloc(&coll));
    for (auto item : refs) {
        ProSelection s = resolve(item);
        ProReference r;
        CK(ProSelectionToReference(s, &r));
        ProSrfcollref cr;
        CK(ProSrfcollrefAlloc(PRO_SURFCOLL_REF_SINGLE, r, &cr));
        ProSrfcollinstr instruction;
        CK(ProSrfcollinstrAlloc(PRO_SURFCOLL_SINGLE_SURF, PRO_B_TRUE, &instruction));
        CK(ProSrfcollinstrReferenceAdd(instruction, cr));
        CK(ProSrfcollectionInstructionAdd(coll, instruction));
        ProSelectionFree(&s);
    }
    CK(ProElementCollectionSet(element, coll));
    ProCollectionFree(&coll);
}
static J generic_mirror(const J &op) {
    J refs = op.value("references", J::array());
    if (refs.empty())
        refs.push_back({{"kind", "part"}});
    bool whole = false;
    int feature_references = 0;
    J kinds = J::array();
    J resolved_refs = J::array();
    for (auto r : refs) {
        std::string kind = r.at("kind");
        if (kind == "part")
            whole = true;
        if (kind == "feature" || kind == "quilt_feature") {
            // Feedback 2026-12-03 S4: PRO_E_MIRROR_REF_ITEMS never accepts a raw
            // PRO_FEATURE (it hangs Creo 10's main thread), so resolve a surface/quilt
            // or curve feature to its owned PRO_QUILT / PRO_CURVE geometry items
            // before calling create().
            feature_references++;
            ProFeature target = feature(r.contains("label") ? r.at("label") : r.at("id"));
            J owned_quilts = J::array();
            ProFeatureGeomitemVisit(&target, PRO_QUILT, collect_geom_ids, nullptr, &owned_quilts);
            if (!owned_quilts.empty()) {
                for (const auto &q : owned_quilts)
                    resolved_refs.push_back({{"kind", "quilt"}, {"id", q.at("id")}});
            } else {
                J owned_curves = J::array();
                ProFeatureGeomitemVisit(&target, PRO_CURVE, collect_geom_ids, nullptr,
                                        &owned_curves);
                if (!owned_curves.empty()) {
                    for (const auto &c : owned_curves)
                        resolved_refs.push_back({{"kind", "curve"}, {"id", c.at("id")}});
                } else {
                    const std::string tail =
                        " Nothing was created or modified: no mirror feature, no geometry copy and "
                        "no revision change";
                    throw std::runtime_error(
                        "mirror could not resolve solid feature '" +
                        r.value("label", std::to_string(target.id)) +
                        "' to a mirrorable quilt or curve (ProMirror.h forbids raw PRO_FEATURE). "
                        "For a solid extrude, use mirror in the same plan as the source extrude, "
                        "set ExtrudeOp.mirror_plane, or mirror the whole part with {kind:'part'}." +
                        tail);
                }
            }
        } else {
            resolved_refs.push_back(r);
        }
        bool known = false;
        for (const auto &seen : kinds)
            if (seen == kind)
                known = true;
        if (!known)
            kinds.push_back(kind);
    }
    if (whole && resolved_refs.size() != 1)
        throw std::runtime_error("Whole-part mirror cannot be mixed with geometry selections");
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE, whole ? PRO_FEAT_GEN_MERGE : PRO_FEAT_SRF_MDL);
    integer(root, PRO_E_SRF_TRANS_TYPE,
            whole ? PRO_SURF_TRANS_TYPE_PART_MIRROR : PRO_SURF_TRANS_TYPE_MIRROR);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op["label"]).c_str());
    set_refs(node(root, PRO_E_MIRROR_REF_ITEMS), resolved_refs);
    ProSelection plane = resolve(op["plane"]);
    ref(root, PRO_E_MIRROR_REF_PLANE, plane);
    ProSelectionFree(&plane);
    integer(root, PRO_E_COPY_NO_COPY,
            op.value("keep_original", true) ? PRO_MIRROR_KEEP_ORIGINAL : PRO_MIRROR_HIDE_ORIGINAL);
    ProFeature f = create(root);
    ProElementFree(&root);
    remember(op, f);
    // DEV-077/R02: publish which native path produced this feature. A feature
    // label is a PRO_FEATURE mirror item, not a geometry selection that Python
    // pretends to expand.
    return J{{"implementation", whole ? "part_mirror" : "reference_mirror"},
             {"reference_kinds", kinds},
             {"feature_reference_count", feature_references}};
}
// FEAT-051: read the created draft's own element tree. Only what the tree
// contains is reported; unreadable fields stay null with their raw query
// codes. No global taper conclusion is drawn here: the pull vector is the
// reference geometry's own direction and the flip is read as stored, so a
// multi-surface draft never pretends to have one 内收/外扩 answer.
static J draft_reference_json(ProElement element, ProError code) {
    J entry = {{"type", nullptr}, {"id", nullptr}, {"query_code", (int)code}};
    if (code != PRO_TK_NO_ERROR || !element)
        return entry;
    ProReference reference = nullptr;
    ProError local = ProElementReferenceGet(element, nullptr, &reference);
    entry["query_code"] = (int)local;
    if (local != PRO_TK_NO_ERROR || !reference)
        return entry;
    ProType type = PRO_TYPE_UNUSED;
    int id = 0;
    ProError type_code = ProReferenceTypeGet(reference, &type);
    ProError id_code = ProReferenceIdGet(reference, &id);
    entry["query_code"] = (int)(type_code ? type_code : id_code);
    if (!type_code && !id_code) {
        entry["type"] = (int)type;
        entry["id"] = id;
        entry["query_code"] = (int)PRO_TK_NO_ERROR;
    }
    return entry;
}
static J draft_pull_vector_json(ProElement element, ProError code) {
    J block = {
        {"frame", "model"}, {"vector", nullptr}, {"source", "unknown"}, {"query_code", nullptr}};
    if (code != PRO_TK_NO_ERROR || !element) {
        if (code != PRO_TK_NO_ERROR)
            block["query_code"] = (int)code;
        return block;
    }
    ProReference reference = nullptr;
    ProError local = ProElementReferenceGet(element, nullptr, &reference);
    if (local != PRO_TK_NO_ERROR || !reference) {
        block["query_code"] = (int)local;
        return block;
    }
    ProSelection selection = nullptr;
    local = ProReferenceToSelection(reference, &selection);
    if (local != PRO_TK_NO_ERROR || !selection) {
        block["query_code"] = (int)local;
        return block;
    }
    ProModelitem item = {};
    local = ProSelectionModelitemGet(selection, &item);
    ProSelectionFree(&selection);
    block["query_code"] = (int)local;
    if (local != PRO_TK_NO_ERROR)
        return block;
    if (item.type == PRO_SURFACE) {
        ProSurface surface;
        local = ProSurfaceInit((ProSolid)board, item.id, &surface);
        if (local != PRO_TK_NO_ERROR) {
            block["query_code"] = (int)local;
            return block;
        }
        ProGeomitemdata *data = nullptr;
        local = ProSurfaceDataGet(surface, &data);
        block["query_code"] = (int)local;
        if (local == PRO_TK_NO_ERROR && data && data->data.p_surface_data &&
            data->data.p_surface_data->type == PRO_SRF_PLANE) {
            block["source"] = "plane_normal";
            block["vector"] = xyz(data->data.p_surface_data->srf_shape.plane.e3);
        }
        if (data)
            ProGeomitemdataFree(&data);
        return block;
    }
    if (item.type == PRO_AXIS) {
        AxisGeometry geometry = inspect_axis_geometry((ProGeomitem *)&item);
        block["query_code"] = (int)geometry.data_code;
        if (geometry.known) {
            block["source"] = "axis_direction";
            block["vector"] = xyz(geometry.direction.data());
        }
    }
    return block;
}
// BUG-102: the direction side is a signed Toolkit enum. Both valid values are
// nonzero, so only AGAINST means the reference direction was reversed.
static J draft_geometry_json(ProFeature &f, bool requested_flip) {
    J block = {{"source", "unknown"},
               {"query_code", nullptr},
               {"neutral_plane", nullptr},
               {"pull_direction", nullptr},
               {"flip", nullptr},
               {"angle_deg", nullptr},
               {"pull_vector", nullptr},
               {"applied_pull_vector", nullptr},
               {"requested_flip", requested_flip},
               {"effective_flip", nullptr},
               {"direction_flip_code", nullptr}};
    ProElement tree = nullptr;
    ProError code = ProFeatureElemtreeExtract(&f, nullptr, PRO_FEAT_EXTRACT_NO_OPTS, &tree);
    block["query_code"] = (int)code;
    if (code != PRO_TK_NO_ERROR)
        return block;
    block["source"] = "feature_tree";
    ProError path_code = PRO_TK_NO_ERROR;
    ProElement neutral =
        get_optional(tree, {PRO_E_DRAFT_SIDE_1, PRO_E_DRAFT_NEUTRAL_PLANE_1}, &path_code);
    block["neutral_plane"] = draft_reference_json(neutral, path_code);
    ProElement pull =
        get_optional(tree, {PRO_E_DIRECTION_COMPOUND, PRO_E_DIRECTION_REFERENCE}, &path_code);
    block["pull_direction"] = draft_reference_json(pull, path_code);
    block["pull_vector"] = draft_pull_vector_json(pull, path_code);
    ProElement flip =
        get_optional(tree, {PRO_E_DIRECTION_COMPOUND, PRO_E_DIRECTION_FLIP}, &path_code);
    if (path_code == PRO_TK_NO_ERROR && flip) {
        int value = 0;
        if (!ProElementIntegerGet(flip, nullptr, &value)) {
            block["direction_flip_code"] = value;
            if (value == PRO_DIRECTION_FLIP_ALONG || value == PRO_DIRECTION_FLIP_AGAINST) {
                const bool reversed = value == PRO_DIRECTION_FLIP_AGAINST;
                block["flip"] = reversed;
                block["effective_flip"] = reversed;
                const J &reference_vector = block["pull_vector"];
                // A datum axis's line endpoints do not establish Creo's signed pull direction.
                if (reference_vector["source"] == "plane_normal") {
                    const J &vector = reference_vector["vector"];
                    const double sign = reversed ? -1.0 : 1.0;
                    block["applied_pull_vector"] = {sign * vector[0].get<double>(),
                                                    sign * vector[1].get<double>(),
                                                    sign * vector[2].get<double>()};
                }
            }
        }
    }
    ProElement angle = get_optional(tree, {PRO_E_DRAFT_SIDE_1, PRO_E_DRAFT_ANGLE_1}, &path_code);
    if (path_code == PRO_TK_NO_ERROR && angle) {
        double value = 0;
        if (!ProElementDoubleGet(angle, nullptr, &value))
            block["angle_deg"] = value;
    }
    ProFeatureElemtreeFree(&f, tree);
    return block;
}
static J draft_reference_application(ProFeature &f, int requested) {
    ProElement tree = nullptr;
    ProError code = ProFeatureElemtreeExtract(&f, nullptr, PRO_FEAT_EXTRACT_NO_OPTS, &tree);
    if (code != PRO_TK_NO_ERROR)
        return reference_application_block(requested, nullptr, "unknown", code);
    J applied = nullptr;
    const char *source = "unknown";
    ProElement appl = get_optional(tree, {PRO_E_STD_SURF_COLLECTION_APPL}, &code);
    if (code == PRO_TK_NO_ERROR && appl) {
        ProCollection collection = nullptr;
        code = ProElementCollectionGet(appl, nullptr, &collection);
        if (code == PRO_TK_NO_ERROR && collection) {
            ProSrfcollinstr *instructions = nullptr;
            code = ProSrfcollectionInstructionsGet(collection, &instructions);
            if (code == PRO_TK_NO_ERROR && instructions) {
                int count = 0;
                ProError size_code = ProArraySizeGet((ProArray)instructions, &count);
                if (size_code == PRO_TK_NO_ERROR && !(count == 0 && requested > 0)) {
                    applied = count;
                    source = "feature_tree";
                } else if (size_code != PRO_TK_NO_ERROR)
                    code = size_code;
                ProSrfcollinstrArrayFree(instructions);
            }
            ProCollectionFree(&collection);
        }
    }
    ProFeatureElemtreeFree(&f, tree);
    return reference_application_block(requested, applied, source, code);
}
static J generic_draft(const J &op) {
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE, PRO_FEAT_DRAFT);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op["label"]).c_str());
    integer(root, PRO_E_DRAFT_TWEAK_OR_INTERSEC, PRO_DRAFT_UI_INTERSECT);
    integer(root, PRO_E_DRAFT_EXTEND, PRO_DRAFT_UI_NO_EXTEND);
    integer(root, PRO_E_DRAFT_SPLIT, PRO_DRAFT_UI_SPLIT_NONE);
    integer(root, PRO_E_DRAFT_CONSTANT_OR_VARIABLE, PRO_DRAFT_UI_CONSTANT);
    integer(root, PRO_E_DRAFT_INCLUDE_TANGENT,
            op.value("include_tangent", false) ? PRO_DRAFT_UI_INC_TANG : PRO_DRAFT_UI_NOT_INC_TANG);
    try {
        surface_collection(node(root, PRO_E_STD_SURF_COLLECTION_APPL), op["surfaces"]);
    } catch (const std::exception &error) {
        J surfaces = op["surfaces"];
        throw std::runtime_error(std::string("failed_reference field=surfaces value=") +
                                 surfaces.dump() + " detail=" + error.what());
    }
    ProElement direction = node(root, PRO_E_DIRECTION_COMPOUND);
    // pull_direction is documented as defaulting to the neutral plane; an
    // explicit null keeps that default instead of resolving a null reference.
    const bool explicit_pull = op.contains("pull_direction") && !op["pull_direction"].is_null();
    const J &pull_reference = explicit_pull ? op["pull_direction"] : op["neutral_plane"];
    ProSelection pull =
        resolve_field(pull_reference, explicit_pull ? "pull_direction" : "neutral_plane_for_pull");
    ref(direction, PRO_E_DIRECTION_REFERENCE, pull);
    ProSelectionFree(&pull);
    integer(direction, PRO_E_DIRECTION_FLIP,
            op.value("flip", false) ? PRO_DIRECTION_FLIP_AGAINST : PRO_DIRECTION_FLIP_ALONG);
    ProElement side = node(root, PRO_E_DRAFT_SIDE_1);
    integer(side, PRO_E_DRAFT_NEUTRAL_OBJECT_TYPE_1, PRO_DRAFT_UI_PLANE);
    ProSelection neutral = resolve_field(op["neutral_plane"], "neutral_plane");
    ref(side, PRO_E_DRAFT_NEUTRAL_PLANE_1, neutral);
    ProSelectionFree(&neutral);
    integer(side, PRO_E_DRAFT_DEPENDENT_1, PRO_DRAFT_UI_INDEPENDENT);
    real(side, PRO_E_DRAFT_ANGLE_1, op["angle"]);
    ProFeature f = {};
    try {
        f = create(root);
    } catch (...) {
        // BUG-102: a bare ProFeatureWithoptionsCreate=-1 gives the caller
        // nothing to act on. Publish the request beside the kernel's own
        // element diagnostics and let the caller see which case it is; the
        // original Toolkit error is rethrown unchanged.
        J failure = J::object();
        failure["api"] = "ProFeatureWithoptionsCreate";
        failure["requested_flip"] = op.value("flip", false);
        failure["angle_deg"] = op["angle"];
        failure["surface_count"] = (int)op["surfaces"].size();
        J sample = J::array();
        for (const auto &entry : feature_error_entries)
            sample.push_back(
                {{"element", entry.element}, {"type", entry.type}, {"error", entry.error}});
        failure["element_errors"] = {{"total", feature_error_total},
                                     {"truncated", feature_error_total > (int)sample.size()},
                                     {"sample", sample}};
        failure["classification"] = sample.empty() ? "no_element_evidence" : "kernel_element_error";
        failure["note"] =
            sample.empty()
                ? "The kernel returned no element diagnostics. On a face bounded by rounds or "
                  "chamfers this usually means the requested angle cannot be built there; try a "
                  "smaller angle, remove the adjacent round/chamfer first, or re-read the surface "
                  "ids with creo_inspect_model before retrying."
                : "The kernel rejected the listed element(s); re-read the neutral/pull references "
                  "and the surface ids with creo_inspect_model before retrying.";
        stage_operation_result({{"draft_failure", failure}});
        ProElementFree(&root);
        throw;
    }
    ProElementFree(&root);
    remember(op, f);
    // FEAT-051: report the tree-proven reference application and the actual
    // draft parameters/direction evidence beside the unchanged request.
    J details = J::object();
    details["draft_geometry"] = draft_geometry_json(f, op.value("flip", false));
    details["reference_application"] = draft_reference_application(f, (int)op["surfaces"].size());
    return details;
}
static J generic_sweep(const J &op) {
    std::string mode = op.value("mode", "add");
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE,
            mode == "surface" ? PRO_FEAT_DATUM_SURF
            : mode == "cut"   ? PRO_FEAT_CUT
                              : PRO_FEAT_PROTRUSION);
    integer(root, PRO_E_FEATURE_FORM, PRO_SWEEP);
    integer(root, PRO_E_SWEEP_TYPE, PRO_SWEEP_TYPE_MULTI_TRAJ);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op["label"]).c_str());
    integer(root, PRO_E_EXT_SURF_CUT_SOLID_TYPE,
            mode == "surface" ? PRO_SWEEP_FEAT_TYPE_SURFACE : PRO_SWEEP_FEAT_TYPE_SOLID);
    integer(root, PRO_E_REMOVE_MATERIAL,
            mode == "cut" ? PRO_SWEEP_MATERIAL_REMOVE : PRO_SWEEP_MATERIAL_ADD);
    integer(root, PRO_E_FEAT_FORM_IS_THIN,
            op.contains("thin") ? PRO_SWEEP_FEAT_FORM_THIN : PRO_SWEEP_FEAT_FORM_NO_THIN);
    if (op.contains("thin")) {
        real(root, PRO_E_THICKNESS, op["thin"]);
        integer(root, PRO_E_STD_MATRLSIDE, PRO_SWEEP_MATERIAL_BOTH_SIDES);
    } else if (mode == "cut")
        integer(root, PRO_E_STD_MATRLSIDE, PRO_SWEEP_MATERIAL_SIDE_ONE);
    ProElement frame = node(root, PRO_E_SWEEP_FRAME_COMP),
               trajectory = node(node(frame, PRO_E_FRM_OPT_TRAJ), PRO_E_OPT_TRAJ);
    integer(trajectory, PRO_E_STD_SEC_METHOD, PRO_SEC_SELECT);
    curve_collection(node(node(trajectory, PRO_E_STD_SEC_SELECT), PRO_E_STD_CURVE_COLLECTION_APPL),
                     sketch_curve_refs(op["trajectory"]));
    ProElement setup = node(frame, PRO_E_FRAME_SETUP);
    // Optional section-frame controls (FEAT-032). Defaults reproduce the original
    // PRO_FRAME_NORM_ORIGIN + PRO_FRAME_MIN + PRO_FRAME_DEFAULT_START_X behaviour.
    // A thread profile needs frame_normal="pivot" + frame_orient="constant" plus a
    // pivot axis; the default rotation-minimizing frame twists relative to the
    // radial direction and would rotate the profile along the helix.
    auto frame_value = [&](const char *key, int fallback) -> int {
        if (!op.contains(key))
            return fallback;
        const J &v = op[key];
        if (v.is_string()) {
            std::string s = v.get<std::string>();
            if (s == "pivot")
                return PRO_FRAME_PIVOT_DIR;
            if (s == "constant_z" || s == "z_direction")
                return PRO_FRAME_CONST_Z_DIR;
            if (s == "origin")
                return PRO_FRAME_NORM_ORIGIN;
            if (s == "constant")
                return PRO_FRAME_CONSTANT;
            if (s == "auto")
                return PRO_FRAME_MIN;
            if (s == "user")
                return PRO_FRAME_USER_START_X;
            if (s == "default_x")
                return PRO_FRAME_DEFAULT_START_X;
            throw std::runtime_error("Unknown sweep frame value: " + s);
        }
        return v.get<int>();
    };
    integer(setup, PRO_E_FRM_NORMAL, frame_value("frame_normal", PRO_FRAME_NORM_ORIGIN));
    integer(setup, PRO_E_FRM_ORIENT, frame_value("frame_orient", PRO_FRAME_MIN));
    integer(setup, PRO_E_FRM_USER_X, frame_value("frame_user_x", PRO_FRAME_DEFAULT_START_X));
    auto frame_direction = [&](int holder, const J &spec) {
        ProElement compound = node(node(setup, holder), PRO_E_DIRECTION_COMPOUND);
        ProSelection direction = resolve(spec);
        ref(compound, PRO_E_DIRECTION_REFERENCE, direction);
        ProSelectionFree(&direction);
        integer(compound, PRO_E_DIRECTION_FLIP,
                spec.value("flip", false) ? PRO_B_TRUE : PRO_B_FALSE);
    };
    if (op.contains("frame_pivot_direction"))
        frame_direction(PRO_E_FRM_PIVOT_DIR, op["frame_pivot_direction"]);
    if (op.contains("frame_z_direction"))
        frame_direction(PRO_E_FRM_CONST_Z, op["frame_z_direction"]);
    if (op.contains("frame_start_x_direction"))
        frame_direction(PRO_E_FRM_START_X, op["frame_start_x_direction"]);
    ProElement profile = node(root, PRO_E_SWEEP_PROF_COMP);
    integer(profile, PRO_E_SWP_SEC_TYPE, PRO_SWEEP_CONST_SECTION);
    integer(node(profile, PRO_E_SWEEP_SECTION), PRO_E_STD_SEC_METHOD, PRO_SEC_SKETCH);
    if (mode == "surface")
        integer(node(root, PRO_E_SWP_ATTR), PRO_E_END_SRF_ATTR,
                op.value("capped", false) ? PRO_SWEEP_END_SRF_CAPPED : PRO_SWEEP_END_SRF_OPEN);
    else
        body_options(root, op);
    ProFeature f = create(root, PRO_FEAT_CR_INCOMPLETE_FEAT);
    ProElementFree(&root);
    CK(ProFeatureElemtreeExtract(&f, nullptr, PRO_FEAT_EXTRACT_NO_OPTS, &root));
    // Creo initializes thin material side while creating an incomplete sweep.
    // Reapply the requested symmetric side when completing its profile.
    if (op.contains("thin")) {
        ProElement side = get(root, {PRO_E_STD_MATRLSIDE});
        int current = 0;
        CK(ProElementIntegerGet(side, nullptr, &current));
        log("SWEEP_THIN_INITIAL_SIDE=%d\n", current);
        CK(ProElementIntegerSet(side, PRO_SWEEP_MATERIAL_BOTH_SIDES));
        CK(ProElementDoubleSet(get(root, {PRO_E_THICKNESS}), op["thin"]));
    }
    J path = J::array({PRO_E_SWEEP_PROF_COMP, PRO_E_SWEEP_SECTION, PRO_E_SKETCHER});
    ProElement sk = get_path(root, path);
    ProSection section;
    CK(ProElementSpecialvalueGet(sk, nullptr, (ProAppData *)&section));
    J extra = populate_profile(section, op);
    CK(ProElementSpecialvalueSet(sk, (ProAppData)section));
    redefine(&f, root);
    CK(ProFeatureElemtreeFree(&f, root));

    // Feedback 2026-12-03 S5: report the actual Creo sweep section frame and
    // verify the solved section vertices against the requested profile when no
    // explicit dimensions/constraints override coordinates.
    J sweep_geometry = J::object();
    ProElement post_tree = nullptr;
    ProSection solved_sec = nullptr;
    bool free_solved_sec = false;
    if (ProFeatureSectionCopy(&f, 0, &solved_sec) == PRO_TK_NO_ERROR && solved_sec) {
        free_solved_sec = true;
    } else if (ProFeatureElemtreeExtract(&f, nullptr, PRO_FEAT_EXTRACT_NO_OPTS, &post_tree) ==
                   PRO_TK_NO_ERROR &&
               post_tree) {
        try {
            ProElement post_sk = get_path(post_tree, path);
            if (ProElementSpecialvalueGet(post_sk, nullptr, (ProAppData *)&solved_sec) !=
                PRO_TK_NO_ERROR)
                solved_sec = nullptr;
        } catch (...) {
            solved_sec = nullptr;
        }
    }
    if (solved_sec) {
        ProMatrix sloc;
        if (ProSectionLocationGet(solved_sec, sloc) == PRO_TK_NO_ERROR) {
            sweep_geometry["section_frame"] = {
                {"u_axis", J::array({sloc[0][0], sloc[0][1], sloc[0][2]})},
                {"v_axis", J::array({sloc[1][0], sloc[1][1], sloc[1][2]})},
                {"normal", J::array({sloc[2][0], sloc[2][1], sloc[2][2]})},
                {"origin", J::array({sloc[3][0], sloc[3][1], sloc[3][2]})}};
        }
        std::vector<std::array<double, 2>> solved_pts;
        ProIntlist sids = nullptr;
        int scount = 0;
        if (ProSectionEntityIdsGet(solved_sec, &sids, &scount) == PRO_TK_NO_ERROR && sids) {
            for (int i = 0; i < scount; i++) {
                ProBoolean is_const = PRO_B_FALSE, is_proj = PRO_B_FALSE;
                if (!ProSectionEntityIsConstruction(solved_sec, sids[i], &is_const) && is_const)
                    continue;
                if (!ProSectionEntityIsProjection(solved_sec, sids[i], &is_proj) && is_proj)
                    continue;
                Pro2dEntdef *def = nullptr;
                if (ProSectionEntityGet(solved_sec, sids[i], &def) != PRO_TK_NO_ERROR || !def)
                    continue;
                if (def->type == PRO_2D_COORD_SYS || def->type == PRO_2D_POINT ||
                    def->type == PRO_2D_CENTER_LINE)
                    continue;
                ProVector p0 = {0, 0, 0}, p1 = {0, 0, 0};
                if (ProSectionEntityEval(solved_sec, sids[i], 0.0, p0, nullptr, nullptr) ==
                    PRO_TK_NO_ERROR)
                    solved_pts.push_back({p0[0], p0[1]});
                if (ProSectionEntityEval(solved_sec, sids[i], 1.0, p1, nullptr, nullptr) ==
                    PRO_TK_NO_ERROR)
                    solved_pts.push_back({p1[0], p1[1]});
            }
            ProArrayFree((ProArray *)&sids);
        }
        if (free_solved_sec)
            ProSectionFree(&solved_sec);
        if (post_tree) {
            ProFeatureElemtreeFree(&f, post_tree);
            post_tree = nullptr;
        }

        const bool has_explicit_solve = (op.contains("dimensions") && !op["dimensions"].empty()) ||
                                        (op.contains("constraints") && !op["constraints"].empty());
        std::vector<std::array<double, 2>> req_pts;
        if (op.contains("profile") && op["profile"].is_array()) {
            for (const auto &ent : op["profile"]) {
                if (!ent.is_object() || ent.value("construction", false))
                    continue;
                std::string etype = ent.value("type", "");
                if (etype == "line") {
                    req_pts.push_back(
                        {ent["start"][0].get<double>(), ent["start"][1].get<double>()});
                    req_pts.push_back({ent["end"][0].get<double>(), ent["end"][1].get<double>()});
                } else if (etype == "rectangle" || etype == "rounded_rectangle") {
                    double x0 = ent["min"][0].get<double>(), y0 = ent["min"][1].get<double>();
                    double x1 = ent["max"][0].get<double>(), y1 = ent["max"][1].get<double>();
                    if (etype == "rectangle") {
                        req_pts.push_back({x0, y0});
                        req_pts.push_back({x1, y0});
                        req_pts.push_back({x1, y1});
                        req_pts.push_back({x0, y1});
                    }
                } else if (etype == "polyline") {
                    for (const auto &pt : ent["points"])
                        req_pts.push_back({pt[0].get<double>(), pt[1].get<double>()});
                }
            }
        }
        if (!req_pts.empty() && !solved_pts.empty()) {
            double r_min_u = HUGE_VAL, r_min_v = HUGE_VAL, r_max_u = -HUGE_VAL, r_max_v = -HUGE_VAL;
            double max_dev = 0.0;
            for (const auto &rp : req_pts) {
                r_min_u = std::min(r_min_u, rp[0]);
                r_min_v = std::min(r_min_v, rp[1]);
                r_max_u = std::max(r_max_u, rp[0]);
                r_max_v = std::max(r_max_v, rp[1]);
                double best = HUGE_VAL;
                for (const auto &sp : solved_pts)
                    best = std::min(best, hypot(rp[0] - sp[0], rp[1] - sp[1]));
                max_dev = std::max(max_dev, best);
            }
            double span = std::max(r_max_u - r_min_u, r_max_v - r_min_v);
            double tol = std::max(0.5, 0.02 * span);
            sweep_geometry["max_vertex_deviation_mm"] = max_dev;
            sweep_geometry["deviation_tolerance_mm"] = tol;
            sweep_geometry["post_check_passed"] = has_explicit_solve || max_dev <= tol;
            log("SWEEP_POST_CHECK max_vertex_deviation_mm=%.6f tol_mm=%.6f explicit_solve=%d\n",
                max_dev, tol, has_explicit_solve ? 1 : 0);
            if (!has_explicit_solve && max_dev > tol) {
                throw std::runtime_error(
                    "SWEEP_PROFILE_DEVIATION: Solved sweep section deviated from requested profile "
                    "vertices by " +
                    std::to_string(max_dev) + " mm (tolerance " + std::to_string(tol) +
                    " mm). Creo's unconstrained sketcher can flip vertices in sweep sections; add "
                    "explicit dimensions/constraints or inspect sweep_geometry.section_frame.");
            }
        }
    }

    extra["section_path"] = path;
    extra["sweep_geometry"] = sweep_geometry;
    remember(op, f, extra);
    return J{{"sweep_geometry", sweep_geometry}};
}
// T03/BUG-032: the first wall is one thin extrusion of one open straight line,
// converted into a native sheetmetal wall. The conversion re-drives the body from
// a single driving face, so a closed contour, an arc or a chain has no defined
// depth/thickness geometry and its depth would be silently replaced by the
// thickness (the reported closed rectangle kept one volume for depth 1 and 30).
// Reject those sections before any feature is created; the independent tool and
// execute_plan share this native path. Only real geometry counts: every section
// built by native/generic.cpp also carries the PRO_2D_COORD_SYS placement entity,
// and ProSectionEntityIdsGet lists it as an entity, so counting raw ids rejected
// every legal one-line section with "2 drawing entities (1 straight lines)".
static double first_wall_line_length(ProFeature sketch) {
    ProSection section = nullptr;
    ProError code = ProFeatureSectionCopy(&sketch, 0, &section);
    if (code)
        throw std::runtime_error("sheetmetal_wall could not read the first wall sketch section "
                                 "(code " +
                                 std::to_string(code) + ")");
    ProIntlist ids = nullptr;
    int count = 0;
    code = ProSectionEntityIdsGet(section, &ids, &count);
    std::string problem;
    if (code)
        problem = "sheetmetal_wall could not list the first wall section entities (code " +
                  std::to_string(code) + ")";
    int curves = 0, lines = 0;
    double length = 0;
    for (int index = 0; problem.empty() && index < count; index++) {
        ProBoolean construction = PRO_B_FALSE, projection = PRO_B_FALSE;
        if (!ProSectionEntityIsConstruction(section, ids[index], &construction) && construction)
            continue;
        if (!ProSectionEntityIsProjection(section, ids[index], &projection) && projection)
            continue;
        Pro2dEntdef *def = nullptr;
        if (ProSectionEntityGet(section, ids[index], &def) || !def) {
            problem = "sheetmetal_wall could not read first wall section entity " +
                      std::to_string(ids[index]);
            break;
        }
        // The section coordinate system is the sketch placement marker added by
        // the section builder, and a point is no curve: neither is first wall
        // geometry, so neither may count as a drawing entity. Every other type
        // (line, arc, circle, spline, polyline, composite curve) still counts, so
        // the "exactly one open straight line" rule keeps rejecting closed
        // contours, arcs and multi-entity chains.
        if (def->type == PRO_2D_COORD_SYS || def->type == PRO_2D_POINT)
            continue;
        if (def->type == PRO_2D_CENTER_LINE)
            continue;
        curves++;
        if (def->type != PRO_2D_LINE)
            continue;
        auto line = (Pro2dLinedef *)def;
        lines++;
        length = hypot(line->end2[0] - line->end1[0], line->end2[1] - line->end1[1]);
    }
    if (ids)
        ProArrayFree((ProArray *)&ids);
    ProSectionFree(&section);
    if (problem.empty() && (curves != 1 || lines != 1))
        problem = "sheetmetal_wall creates the first wall from exactly one open straight line; "
                  "the section has " +
                  std::to_string(curves) + " drawing entities (" + std::to_string(lines) +
                  " straight lines). Closed contours, arcs, splines and multi-entity chains are "
                  "not supported for the first wall";
    if (problem.empty() && !(length > 0))
        problem = "sheetmetal_wall requires a straight line with a nonzero length";
    if (!problem.empty())
        throw std::runtime_error(problem);
    log("SHEETMETAL_WALL_LINE_LENGTH_MM=%.12f\n", length);
    return length;
}
// BUG-090: ProSmtPartThicknessValueGet is not declared in every SDK generation
// (Creo 10 lacks it, 2026-10-29/30 external build reports). The generated
// MECHDOG_HAS_ capability macros keep missing APIs out of the compile unit, and
// every caller here reads the part-level thickness through this one helper.
// Without the value getter the fallbacks read the same model state through the
// thickness dimension or the SMT_THICKNESS parameter that drives it
// (BUG-032/T03), so the value still comes from the model and never from the
// request. When no path can read a value the caller must treat the thickness as
// unknown: the first wall then fails explicitly and only informational fields
// may degrade to null.
static bool part_thickness_read(double *mm) {
#ifdef MECHDOG_HAS_ProSmtPartThicknessValueGet
    return ProSmtPartThicknessValueGet(ProMdlToPart(board), mm) == PRO_TK_NO_ERROR;
#else
#ifdef MECHDOG_HAS_ProSmtPartThicknessGet
    ProDimension dimension;
    if (ProSmtPartThicknessGet(ProMdlToPart(board), &dimension) == PRO_TK_NO_ERROR &&
        ProDimensionValueGet(&dimension, mm) == PRO_TK_NO_ERROR)
        return true;
#endif
    ProModelitem owner;
    if (ProMdlToModelitem(board, &owner) != PRO_TK_NO_ERROR)
        return false;
    ProName param_name;
    wcscpy_s(param_name, L"SMT_THICKNESS");
    ProParameter param;
    if (ProParameterInit(&owner, param_name, &param) != PRO_TK_NO_ERROR)
        return false;
    ProParamvalue value = {};
    if (ProParameterValueWithUnitsGet(&param, &value, nullptr) != PRO_TK_NO_ERROR ||
        value.type != PRO_PARAM_DOUBLE)
        return false;
    *mm = value.value.d_val;
    return true;
#endif
}
static void generic_sheetmetal_wall(const J &op) {
    // Preserve the editable driving sketch, then convert its thin native extrusion.
    J state = inspection();
    if (state["has_solid"].get<bool>())
        throw std::runtime_error(
            "sheetmetal_wall creates the first wall; attach later walls with sheetmetal_flange");
    double thickness = op["thickness"].get<double>();
    double depth = op["depth"].get<double>();
    double line_length = first_wall_line_length(feature(op["sketch"]));
    std::string base = "b_" + op["label"].get<std::string>().substr(0, 25);
    J extrude = {{"op", "extrude"},
                 {"label", base},
                 {"sketch", op["sketch"]},
                 {"depth", op["depth"]},
                 {"mode", "add"},
                 {"direction", op.value("direction", "positive")},
                 {"thin", op["thickness"]},
                 {"new_body", true},
                 {"skip_empty_body_cleanup", true}};
    extrude_or_revolve(extrude, false);
    state = inspection();
    int active = -1;
    for (auto item : state["bodies"])
        if (item["state"].get<int>() == PRO_BODY_STATE_ACTIVE)
            active = item["id"];
    if (active < 0)
        throw std::runtime_error("No active thin body");
    ProSelection body = selection(active, PRO_BODY);
    // The conversion re-thickens the body along the driving face normal with
    // PRO_E_STD_SMT_THICKNESS. Driving from the largest face replaced the requested
    // depth with the thickness whenever thickness > depth (185x232x1 became
    // 185x232x232 = 9957440 mm3, BUG-032), so the driving face must be normal to
    // the sheet thickness axis and let the conversion keep the thin section.
    J body_box;
    for (auto item : state["bodies"])
        if (item["id"].get<int>() == active && item.contains("bbox"))
            body_box = item["bbox"];
    if (!body_box.is_array() || body_box.size() != 2)
        throw std::runtime_error("Sheetmetal conversion needs the new wall body outline");
    V extent = {}, low = vec(body_box[0]), high = vec(body_box[1]);
    for (int i = 0; i < 3; i++)
        extent[i] = fabs(high[i] - low[i]);
    int axis = -1;
    double closest = 1e9;
    for (int i = 0; i < 3; i++) {
        double relative = fabs(extent[i] - thickness) / thickness;
        if (relative < closest) {
            closest = relative;
            axis = i;
        }
    }
    if (axis < 0 || closest > 0.02)
        throw std::runtime_error(
            "Sheetmetal conversion could not identify the sheet thickness axis of the new wall; "
            "the body extents do not contain the requested thickness " +
            std::to_string(thickness) +
            " mm, so the wall cannot keep the requested depth and thickness");
    J face;
    double best = -1;
    for (auto surf : state["surfaces"]) {
        if (!surf.contains("normal"))
            continue;
        V normal = vec(surf["normal"]);
        if (fabs(normal[axis]) < 0.999)
            continue;
        V a = vec(surf["bbox"][1]), b = vec(surf["bbox"][0]);
        if (fabs(a[axis] - b[axis]) > 1e-6)
            continue; // Only faces bounding the body on the thickness axis.
        double area = 1;
        for (int i = 0; i < 3; i++)
            if (i != axis)
                area *= fabs(a[i] - b[i]);
        if (area > best) {
            best = area;
            face = surf;
        }
    }
    if (face.is_null())
        throw std::runtime_error("Sheetmetal conversion needs a planar driving face normal to "
                                 "the sheet thickness axis");
    log("SHEETMETAL_WALL_DRIVING_FACE id=%d axis=%d normal=%.9f,%.9f,%.9f area_mm2=%.9f\n",
        face["id"].get<int>(), axis, vec(face["normal"])[0], vec(face["normal"])[1],
        vec(face["normal"])[2], best);
    ProSelection drive = selection(face["id"], PRO_SURFACE);
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE, PRO_FEAT_DATUM_SURF);
    integer(root, PRO_E_DTM_SRF_TYPE, PRO_DTM_SRF_AS_WALL);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op["label"]).c_str());
    ref(root, PRO_E_SMT_CONV_BODY, body);
    ref(root, PRO_E_SMT_DRV_SURF, drive);
    real(root, PRO_E_STD_SMT_THICKNESS, op["thickness"]);
    integer(root, PRO_E_STD_MATRLSIDE, 0);
    integer(root, PRO_E_STD_SMT_SWAP_DRV_SIDE, 0);
    integer(root, PRO_E_SMT_ADJACENT_RND_OPTS, PRO_SMT_ADJ_RND_RECREATE);
    integer(root, PRO_E_SMT_KEEP_NOT_CLASS_SURFS, PRO_SMT_IGNORE_NOT_CLASS_SURFS);
    ProFeature f = create(root);
    ProElementFree(&root);
    ProSelectionFree(&body);
    ProSelectionFree(&drive);
    state = inspection();
    bool native_smt = false;
    ProSolidBody *bodies = nullptr;
    CK(ProSolidBodiesCollect((ProSolid)board, &bodies));
    int count;
    CK(ProArraySizeGet((ProArray)bodies, &count));
    for (int i = 0; i < count; i++) {
        ProBoolean smt;
        if (!ProSolidBodyIsSheetmetal(&bodies[i], &smt) && smt)
            native_smt = true;
    }
    ProArrayFree((ProArray *)&bodies);
    if (!native_smt)
        throw std::runtime_error("No native sheetmetal body was produced");
    // Supported first walls keep the declared parameters: one straight line of
    // length L, thin width = thickness, extrusion depth = depth, so the wall is
    // L x thickness x depth. Anything else means the conversion traded one
    // parameter for another, which must not surface as a silent success.
    double expected = line_length * thickness * depth, measured = volume();
    log("SHEETMETAL_WALL_VOLUME line_mm=%.9f thickness_mm=%.9f depth_mm=%.9f expected_mm3=%.9f "
        "measured_mm3=%.9f\n",
        line_length, thickness, depth, expected, measured);
    if (fabs(measured - expected) > std::max(0.01, expected * 1e-3))
        throw std::runtime_error(
            "Sheetmetal wall volume " + std::to_string(measured) +
            " mm3 does not match line length x thickness x depth (" + std::to_string(expected) +
            " mm3); the native conversion changed the requested depth or thickness");
    // BUG-032/T03: the PRO_E_STD_SMT_THICKNESS element above only drives the
    // converted body geometry. The part-level sheetmetal thickness - the
    // dimension ProSmtPartThicknessGet returns and ProSmtPartThicknessValueGet
    // reads - keeps the template default (3.71 mm was read back on a 1 mm wall,
    // T11 round 6), so every downstream thickness rule computes against the
    // wrong value. Sync that dimension to the requested thickness, re-prove the
    // geometry, and fail when either side disagrees; wall_contract records what
    // the part actually reports, never a request echo.
    double part_before = 0;
    if (!part_thickness_read(&part_before))
        throw std::runtime_error(
            "sheetmetal_wall could not read the part-level sheetmetal thickness after the "
            "conversion, so the requested thickness cannot be proven to be in effect");
    log("SHEETMETAL_WALL_PART_THICKNESS before_mm=%.9f requested_mm=%.9f\n", part_before,
        thickness);
    bool synced = false;
    if (fabs(part_before - thickness) > 1e-6) {
        // BUG-032/T03 live (2026-10-30): setting the dimension returned by
        // ProSmtPartThicknessGet reports PRO_TK_NO_ERROR but has no effect - the
        // regeneration that follows recomputes the sheetmetal relations and puts the
        // template default back (3.71 mm stayed on every case). The part thickness is
        // driven by the SMT_THICKNESS parameter, so set that and keep the dimension
        // write only as a fallback for a part that does not expose the parameter.
        ProModelitem owner;
        CK(ProMdlToModelitem(board, &owner));
        ProName param_name;
        wcscpy_s(param_name, L"SMT_THICKNESS");
        ProParameter param;
        if (ProParameterInit(&owner, param_name, &param) == PRO_TK_NO_ERROR) {
            ProParamvalue value = {};
            value.type = PRO_PARAM_DOUBLE;
            value.value.d_val = thickness;
            CK(ProParameterValueWithUnitsSet(&param, &value, nullptr));
            log("SHEETMETAL_WALL_PART_THICKNESS driver=SMT_THICKNESS set_mm=%.9f\n", thickness);
        } else {
#ifdef MECHDOG_HAS_ProSmtPartThicknessGet
            ProDimension dimension;
            CK(ProSmtPartThicknessGet(ProMdlToPart(board), &dimension));
            CK(ProDimensionValueSet(&dimension, thickness));
            log("SHEETMETAL_WALL_PART_THICKNESS driver=dimension_fallback set_mm=%.9f\n",
                thickness);
#else
            throw std::runtime_error(
                "sheetmetal_wall cannot sync the part thickness: the model exposes no "
                "SMT_THICKNESS parameter and this SDK build has no "
                "ProSmtPartThicknessGet dimension fallback");
#endif
        }
        CK(ProSolidRegenerate((ProSolid)board, PRO_REGEN_NO_FLAGS));
        double regenerated = volume();
        log("SHEETMETAL_WALL_PART_THICKNESS synced_mm=%.9f regenerated_mm3=%.9f\n", thickness,
            regenerated);
        if (fabs(regenerated - expected) > std::max(0.01, expected * 1e-3))
            throw std::runtime_error(
                "sheetmetal_wall part thickness sync changed the wall geometry: volume " +
                std::to_string(regenerated) +
                " mm3 no longer matches line length x thickness x depth (" +
                std::to_string(expected) + " mm3)");
        measured = regenerated;
        synced = true;
    }
    double part_after = 0;
    if (!part_thickness_read(&part_after))
        throw std::runtime_error("sheetmetal_wall could not re-read the part-level sheetmetal "
                                 "thickness after the sync");
    if (fabs(part_after - thickness) > 1e-6)
        throw std::runtime_error(
            "sheetmetal_wall left the part-level sheetmetal thickness at " +
            std::to_string(part_after) + " mm instead of the requested wall thickness " +
            std::to_string(thickness) +
            " mm; the conversion did not sync the part thickness parameter, so thickness "
            "rules must not run against this wall");
    // P08/BUG-032/FEAT-008: publish the measured frame and the measured wall
    // faces. Every value comes from the created model (the sketch's recorded
    // frame, the converted body bbox and the sheetmetal surface types); the
    // request is never echoed as evidence. A correct volume alone cannot show
    // a swapped depth/thickness pair or an unexpected wall-face orientation -
    // the 2026-10-31 feedback built a geometrically perfect 185x232x1 plate
    // whose green/white wall faces were the 185x1 rim strips.
    J frame = nullptr;
    J wall_face_ids = J::array();
    bool wall_faces_complete = true;
    V wall_center = {};
    bool wall_center_known = false;
    for (auto item : state["bodies"])
        if (item.contains("bbox") && item["bbox"].is_array() && item["bbox"].size() == 2) {
            V low = vec(item["bbox"][0]), high = vec(item["bbox"][1]);
            wall_center = scale(add(low, high), 0.5);
            wall_center_known = true;
            break;
        }
    for (auto surf : state["surfaces"]) {
        if (!surf.contains("sheetmetal_type")) {
            wall_faces_complete = false;
            continue;
        }
        int smt_type = surf["sheetmetal_type"].get<int>();
        if ((smt_type == PRO_SMT_SURF_FACE || smt_type == PRO_SMT_SURF_OFFSET) &&
            wall_face_ids.size() < 64)
            wall_face_ids.push_back(surf["id"]);
    }
    const J *sketch_record =
        op["sketch"].is_string() ? alias_entry(op["sketch"].get<std::string>()) : nullptr;
    if (sketch_record && sketch_record->contains("normal") && sketch_record->contains("origin") &&
        wall_center_known) {
        V sketch_normal = normalized(vec((*sketch_record)["normal"]));
        V sketch_origin = vec((*sketch_record)["origin"]);
        V delta = add(wall_center, scale(sketch_origin, -1));
        V depth_direction = scale(sketch_normal, dot(delta, sketch_normal) >= 0 ? 1.0 : -1.0);
        V thickness_direction = vec(face["normal"]);
        V face_origin = face.contains("origin") ? vec(face["origin"]) : wall_center;
        double material = dot(add(wall_center, scale(face_origin, -1)), thickness_direction);
        frame = {{"sketch_normal", xyz(sketch_normal.data())},
                 {"sketch_origin", xyz(sketch_origin.data())},
                 {"depth_direction", xyz(depth_direction.data())},
                 {"thickness_direction", xyz(thickness_direction.data())},
                 {"material_side",
                  material < 0 ? "opposite_thickness_direction" : "along_thickness_direction"}};
    }
    // Evidence-based, non-blocking hint: thickness >= depth is exactly the
    // signature of the historical depth/thickness swap (BUG-032 T03), but a
    // thick gauge is a legal input, so this only restates the measured axes
    // and the standard recipe - it never rejects.
    J parameter_hint = nullptr;
    if (!frame.is_null() && thickness >= depth)
        parameter_hint =
            "thickness >= depth: thickness is the sheet gauge spread centered on the sketch "
            "line and depth grows one-sided along the signed sketch normal, so a gauge larger "
            "than the depth means the wall faces (wall_face_ids) are not the largest faces. "
            "Flanges attach on those green/white wall faces. For the standard horizontal base "
            "plate recipe see examples/sheetmetal_base_yz.json. This hint does not reject the "
            "wall.";
    remember(op, f,
             {{"base_feature", base},
              {"construction", "thin_extrude_then_native_sheetmetal_conversion"},
              {"wall_contract",
               {{"line_length_mm", line_length},
                {"expected_volume_mm3", expected},
                {"measured_volume_mm3", measured},
                {"driving_face_id", face["id"]},
                {"driving_axis", axis},
                {"part_thickness_before_mm", part_before},
                {"part_thickness_mm", part_after},
                {"part_thickness_synced", synced},
                {"frame", frame},
                {"wall_face_ids", wall_face_ids},
                {"wall_face_ids_complete", wall_faces_complete},
                {"parameter_hint", parameter_hint}}}});
}
static void generic_sheetmetal_unbend(const J &op) {
    bool back = op["op"] == "sheetmetal_bend_back", flat = op["op"] == "sheetmetal_flat_pattern";
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE,
            back   ? PRO_FEAT_BEND_BACK
            : flat ? PRO_FEAT_FLAT_PAT
                   : PRO_FEAT_UNBEND);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op["label"]).c_str());
    bool all = op["references"].empty();
    integer(root, back ? PRO_E_SMT_BEND_BACK_SUB_TYPE : PRO_E_SMT_UNBEND_SUB_TYPE, all ? 0 : 1);
    ProElement fixed = node(root, PRO_E_SMT_PRIMARY_FIXED_GEOM);
    ProSelection s = resolve(op["fixed_surface"]);
    ref(fixed, PRO_E_SMT_FIXED_REF, s);
    ProSelectionFree(&s);
    integer(fixed, PRO_E_SMT_FIXED_REF_SIDE, PRO_SMT_FIXED_SIDE_UNDEF);
    if (!all) {
        ProElement arr = node(root, back ? PRO_E_SMT_BBACK_REF_ARR : PRO_E_SMT_UNBEND_REF_ARR);
        for (auto reference : op["references"]) {
            ProElement item = node(arr, back ? PRO_E_SMT_BBACK_REF : PRO_E_SMT_UNBEND_REF);
            s = resolve(reference);
            ref(item, back ? PRO_E_SMT_BBACK_SINGLE_REF : PRO_E_SMT_UNBEND_SINGLE_REF, s);
            ProSelectionFree(&s);
        }
    }
    if (!back) {
        ProElement relief = node(root, PRO_E_SMT_ADD_CORNER_RELIEFS_OPTS);
        CK(ProElementBooleanSet(node(relief, PRO_E_SMT_ADD_CORNER_RELIEFS), PRO_B_FALSE));
        CK(ProElementBooleanSet(node(root, PRO_E_SMT_FLATTEN_FORM_WALLS), PRO_B_FALSE));
        CK(ProElementBooleanSet(node(root, PRO_E_SMT_FLATTEN_ALL_FORMS), PRO_B_FALSE));
        CK(ProElementBooleanSet(node(root, PRO_E_SMT_FLATTEN_PROJ_CUTS), PRO_B_FALSE));
        CK(ProElementBooleanSet(node(root, PRO_E_SMT_MERGE_SAME_SIDES), PRO_B_TRUE));
    }
    ProFeature f = create(root);
    ProElementFree(&root);
    remember(op, f);
}
// FEAT-119: the sketched bend (Creo "Bend", PRO_FEAT_BEND). The 2026-12-04 TXT
// feedback (5.1) named it as the core blocker: the arm is drawn flat and then
// bent along a line, which sheetmetal_flange cannot express because it needs a
// free edge. The bend line comes from an existing sketch feature on the wall
// face (PRO_E_SEC_USE_SKETCH), so the caller keeps this project's own sketch
// frame instead of an undocumented section frame, and the reference surface is
// resolved with the same selector contract as every other surface reference.
//
// PRO_E_SMT_BEND_FIXED_SIDE / _LOCATION / _DIRECTION are ProBendSide
// (PRO_SMT_BEND_SIDE_ONE = 0, PRO_SMT_BEND_SIDE_TWO = 1). The SDK does not say
// which physical side "one" is: it depends on the bend line's direction on the
// reference surface. The receipt therefore echoes the requested enum values
// together with the measured post-bend envelope, so a caller that needs the
// other side can see it instead of guessing.
static int bend_side_value(const std::string &name, const char *field, bool allow_both = false) {
    if (name == "one")
        return PRO_SMT_BEND_SIDE_ONE;
    if (name == "two")
        return PRO_SMT_BEND_SIDE_TWO;
    if (allow_both && name == "both")
        return PRO_SMT_BEND_BOTH_SIDES;
    throw std::runtime_error(std::string("sheetmetal_bend ") + field +
                             (allow_both ? " must be 'one', 'two' or 'both' (ProBendSide); got '"
                                         : " must be 'one' or 'two' (ProBendSide); got '") +
                             name + "'");
}
// FEAT-119: derive the bend line chain from a sketch feature.
//
// The SDK documents PRO_SMT_BEND_LINE_SKETCH with PRO_E_SEC_USE_SKETCH, but the
// 2026-12-04 live probe on Creo 10 refused that tree with
// ProFeatureWithoptionsCreate=-1 and an empty element error list for a sketch
// that was itself created on the reference face (all four side/face variants).
// The same line accepted as PRO_SMT_BEND_LINE_CURVE bends correctly, so the
// sketch route is delivered through the curve form: the sketch's own curve
// chain is read out of the feature and handed to the proven tree. A single
// composite chain wins; otherwise the sketch's plain curves are passed as the
// chain and Creo validates that they are linear.
static J bend_line_curves(ProFeature sketch_f) {
    J owned = J::array();
    CK(ProFeatureGeomitemVisit(&sketch_f, PRO_CURVE, collect_geom_ids, nullptr, &owned));
    J composite = J::array(), plain = J::array();
    for (auto entry : owned) {
        const int curve_id = entry.value("id", 0);
        ProCurve curve;
        if (ProCurveInit((ProSolid)board, curve_id, &curve) != PRO_TK_NO_ERROR)
            continue;
        ProEnttype kind = (ProEnttype)0;
        if (ProCurveTypeGet(curve, &kind) != PRO_TK_NO_ERROR)
            continue;
        double length = 0.0;
        if (ProCurveLengthEval(curve, &length) == PRO_TK_NO_ERROR && length <= 1e-9)
            continue;
        J reference = {{"kind", "curve"}, {"id", curve_id}};
        if (kind == PRO_ENT_CMP_CRV)
            composite.push_back(reference);
        else
            plain.push_back(reference);
    }
    // A single line curve bends correctly; the sketch's composite curve is
    // refused by regeneration even when it is the same single line, so the
    // plain curves are the primary chain and the composite is only the
    // fallback when the sketch holds nothing else.
    if (plain.size() >= 1)
        return plain;
    if (composite.size() == 1)
        return J::array({composite[0]});
    throw std::runtime_error(
        "sheetmetal_bend sketch contains no curve that can serve as the bend line; draw one "
        "straight line in the sketch, or pass curves explicitly");
}

// Bend-end relief is shared by sheetmetal_flange and sheetmetal_bend; both use
// the same rectangular notch with an explicit blind width and depth
// (ProSmtFlangeWall.h ProBendRlfType). The definitions live here because the
// bend, declared below, is the first consumer in this translation unit.
static int bend_relief_type_code(const std::string &name) {
    if (name == "none")
        return PRO_BEND_RLF_NONE;
    if (name == "rip")
        return PRO_BEND_RLF_RIP;
    if (name == "stretch")
        return PRO_BEND_RLF_STRETCH;
    if (name == "rectangular")
        return PRO_BEND_RLF_RECTANGULAR;
    if (name == "obround")
        return PRO_BEND_RLF_OBROUND;
    return -1;
}

static bool bend_relief_uses_dimensions(int type_code) {
    return type_code == PRO_BEND_RLF_RECTANGULAR || type_code == PRO_BEND_RLF_OBROUND;
}

static void flange_relief_side(ProElement relief, int side, int type_code, double width,
                               double depth) {
    ProElement item = node(relief, side);
    integer(item, PRO_E_BEND_RELIEF_TYPE, type_code);
    if (!bend_relief_uses_dimensions(type_code))
        return;
    // SDK note: width and blind depth apply to rectangular and obround notches;
    // rip and stretch take no width/depth values. Depth is measured from the bend edge.
    real(item, PRO_E_BEND_RELIEF_WIDTH, width);
    integer(item, PRO_E_BEND_RELIEF_DEPTH_TYPE, PRO_BEND_RLF_DEPTH_BLIND);
    real(item, PRO_E_BEND_RELIEF_DEPTH, depth);
}

// DEV-051 T11 2026-10-30: Creo fills every relief element the tree omits with part
// defaults - the flange_expected.xml probes show PARAM (5) and all-zero values - so a
// silently reset request would leave a plain wall while the caller still reads
// "rectangular" from its own request echo. After a successful create the relief
// section is read back out of the created feature tree: values are recorded and the
// request-vs-created comparison fails the feature when the written values did not
// persist. Length type, length and angle are recorded but not asserted; leaving them
// unset is deliberate and their effective defaults remain an open live question.
static J flange_relief_side_echo(ProElement relief, int side) {
    ProElement item = get_path(relief, J::array({side}));
    int type = -1, depth_type = -1, length_type = -1;
    double width = 0, depth = 0, length = 0, angle = 0;
    CK(ProElementIntegerGet(get_path(item, J::array({PRO_E_BEND_RELIEF_TYPE})), nullptr, &type));
    CK(ProElementDoubleGet(get_path(item, J::array({PRO_E_BEND_RELIEF_WIDTH})), nullptr, &width));
    CK(ProElementIntegerGet(get_path(item, J::array({PRO_E_BEND_RELIEF_DEPTH_TYPE})), nullptr,
                            &depth_type));
    CK(ProElementDoubleGet(get_path(item, J::array({PRO_E_BEND_RELIEF_DEPTH})), nullptr, &depth));
    CK(ProElementIntegerGet(get_path(item, J::array({PRO_E_BEND_RELIEF_LENGTH_TYPE})), nullptr,
                            &length_type));
    CK(ProElementDoubleGet(get_path(item, J::array({PRO_E_BEND_RELIEF_LENGTH})), nullptr, &length));
    CK(ProElementDoubleGet(get_path(item, J::array({PRO_E_BEND_RELIEF_ANGLE})), nullptr, &angle));
    return {{"type", type},      {"width_mm", width},          {"depth_type", depth_type},
            {"depth_mm", depth}, {"length_type", length_type}, {"length_mm", length},
            {"angle", angle}};
}

// Gap 5.1 (2026-12-04): a bend receipt that only echoes the request cannot
// prove where the sheet folded. Measure the material envelope with the same
// tessellated solid-union scan the inspection uses, before and after the bend,
// so the caller gets the requested post-fold assertion instead of being told to
// read it from a later inspection. A failed measurement stays explicit.
static J sheetmetal_bend_envelope(ProSolid part) {
    solid_bounds::Bounds bounds;
    const auto scale = length_scale_to_mm((ProMdl)part, inspect_length_units(part));
    if (!scale.known)
        return {{"status", "unavailable"}, {"reason", "unknown_length_unit"}};
    const ProMatrix to_mm = {
        {scale.scale, 0, 0, 0}, {0, scale.scale, 0, 0}, {0, 0, scale.scale, 0}, {0, 0, 0, 1}};
    const ProError code = solid_bounds::scan_part(part, to_mm, bounds);
    if (code != PRO_TK_NO_ERROR || bounds.reason || bounds.facets <= 0)
        return {{"status", "unavailable"},
                {"reason", bounds.reason
                               ? J(bounds.reason)
                               : (code == PRO_TK_NO_ERROR ? J("no_solid") : J("scan_failed"))},
                {"query_code", static_cast<int>(code)}};
    return {
        {"status", "measured"},
        {"basis", "tessellated_solid_union"},
        {"target_chord_height_mm", solid_bounds::target_chord_mm},
        {"min", {bounds.lo[0], bounds.lo[1], bounds.lo[2]}},
        {"max", {bounds.hi[0], bounds.hi[1], bounds.hi[2]}},
        {"size",
         {bounds.hi[0] - bounds.lo[0], bounds.hi[1] - bounds.lo[1], bounds.hi[2] - bounds.lo[2]}}};
}

// MCP-P10-01 (2026-12-05): a flange on a bend line that only spans part of the
// sheet trims the adjacent material on the same side of the line instead of
// leaving it in place. Creo offers no documented "trim_adjacent=false" element,
// so the executor measures the pre/post material envelope and reports any axis
// whose span shrank by more than the bend allowance (radius + sheet thickness).
// A legitimate flange only consumes the bend zone at its attachment edge; a
// larger inward move means pre-existing material disappeared.
static bool sheetmetal_body_thickness_mm(double *value) {
#if defined(MECHDOG_HAS_ProSmtBodyThicknessValueGet) &&                                            \
    !defined(MECHDOG_FORCE_NO_SHEETMETAL_THICKNESS_API)
    // The default body is not necessarily the sheetmetal material body: the
    // gauge call fails on it while the wall body answers. Pick the same body
    // planar_wall_bodies() trusts (one sheetmetal body with material), so the
    // flange loss threshold uses the real gauge.
    ProSolidBody *bodies = nullptr;
    if (ProSolidBodiesCollect((ProSolid)board, &bodies) != PRO_TK_NO_ERROR)
        return false;
    int count = 0;
    if (ProArraySizeGet((ProArray)bodies, &count) != PRO_TK_NO_ERROR) {
        ProArrayFree((ProArray *)&bodies);
        return false;
    }
    int material_index = -1;
    double material_size = 0.0;
    int material_count = 0;
    for (int index = 0; index < count; ++index) {
        ProBoolean sheetmetal = PRO_B_FALSE;
        if (ProSolidBodyIsSheetmetal(&bodies[index], &sheetmetal) != PRO_TK_NO_ERROR || !sheetmetal)
            continue;
        ProOutline outline = {};
        if (ProSolidBodyOutlineGet(&bodies[index], outline) != PRO_TK_NO_ERROR)
            continue;
        double size = 0.0;
        for (int axis = 0; axis < 3; ++axis)
            size += std::fabs(outline[1][axis] - outline[0][axis]);
        if (size <= 1e-9)
            continue;
        ++material_count;
        if (size > material_size) {
            material_size = size;
            material_index = index;
        }
    }
    bool known = false;
    if (material_count == 1 && material_index >= 0) {
        double thickness = 0.0;
        if (ProSmtBodyThicknessValueGet(&bodies[material_index], &thickness) == PRO_TK_NO_ERROR &&
            std::isfinite(thickness) && thickness > 0.0) {
            const auto scale =
                length_scale_to_mm((ProMdl)board, inspect_length_units((ProSolid)board));
            *value = scale.known ? thickness * scale.scale : thickness;
            known = true;
        }
    }
    ProArrayFree((ProArray *)&bodies);
    if (known)
        return true;
#endif
    // This SDK generation declares no body gauge read (planar_wall reports
    // thickness_body_code=-1), so fall back to the part's SMT_THICKNESS
    // parameter that the first wall itself drove. Only a positive finite value
    // is used; otherwise the caller keeps status=unavailable.
    ProModelitem owner;
    if (ProMdlToModelitem((ProMdl)board, &owner) == PRO_TK_NO_ERROR) {
        ProName name;
        wcscpy_s(name, L"SMT_THICKNESS");
        ProParameter parameter;
        if (ProParameterInit(&owner, name, &parameter) == PRO_TK_NO_ERROR) {
            ProParamvalue parameter_value = {};
            if (ProParameterValueWithUnitsGet(&parameter, &parameter_value, nullptr) ==
                PRO_TK_NO_ERROR) {
                double thickness = 0.0;
                if (parameter_value.type == PRO_PARAM_DOUBLE)
                    thickness = parameter_value.value.d_val;
                else if (parameter_value.type == PRO_PARAM_INTEGER)
                    thickness = static_cast<double>(parameter_value.value.i_val);
                if (std::isfinite(thickness) && thickness > 0.0) {
                    const auto scale =
                        length_scale_to_mm((ProMdl)board, inspect_length_units((ProSolid)board));
                    *value = scale.known ? thickness * scale.scale : thickness;
                    return true;
                }
            }
        }
    }
    (void)value;
    return false;
}

static J flange_adjacent_material_block(const J &before, const J &after, double radius) {
    J block = {{"status", "unavailable"},
               {"basis", "tessellated_solid_union"},
               {"threshold_mm", nullptr},
               {"sheet_thickness_mm", nullptr},
               {"axes", J::array()},
               {"note",
                "compares the material envelope before and after the flange; an axis span that "
                "shrinks by more than radius + sheet thickness lost pre-existing material "
                "outside the bend zone"}};
    if (before.value("status", std::string()) != "measured" ||
        after.value("status", std::string()) != "measured") {
        block["reason"] = "envelope_unavailable";
        return block;
    }
    double thickness = 0.0;
    if (!sheetmetal_body_thickness_mm(&thickness)) {
        block["reason"] = "sheet_thickness_unavailable";
        return block;
    }
    const double threshold = radius + thickness + 0.05;
    block["threshold_mm"] = threshold;
    block["sheet_thickness_mm"] = thickness;
    const char *axes[] = {"x", "y", "z"};
    J losses = J::array();
    for (int axis = 0; axis < 3; ++axis) {
        const double before_size = before.at("size")[axis].get<double>();
        const double after_size = after.at("size")[axis].get<double>();
        const double shrink = before_size - after_size;
        if (shrink > threshold) {
            losses.push_back({{"axis", axes[axis]},
                              {"removed_span_mm", shrink},
                              {"before_min_mm", before.at("min")[axis]},
                              {"before_max_mm", before.at("max")[axis]},
                              {"after_min_mm", after.at("min")[axis]},
                              {"after_max_mm", after.at("max")[axis]}});
        }
    }
    block["axes"] = losses;
    block["status"] = losses.empty() ? "none" : "detected";
    if (!losses.empty())
        block["warning"] =
            "the flange removed material on the same side of the bend line outside the bend "
            "zone; Creo has no native trim_adjacent=false. Split the adjacent material away "
            "first (sheetmetal_split_area) or use a local sheetmetal_bend with relief.";
    return block;
}

static int flange_geometry_edge_id(const J &);
static void bend_height_route_to_flange(const J &op, const J &bend_curves, double angle,
                                        double radius);

// MCP-P10-02 direct fix (2026-12-05): a local bend line that lies exactly on a
// free sheet edge is geometrically a flange, not a Bend. The live matrix proved
// every Bend variant over the P10 notch either fails regeneration or folds the
// wrong region, while the flange on the same edge produces the ear. The height
// route therefore reads the one straight bend-line curve, converts its endpoints
// to millimetres and reuses the flange edge resolver (exactly one undirected
// match). It never creates a Bend first, so no unregenerated feature is left.
static bool bend_line_edge_geometry(const J &curve_ref, double tolerance, J &edge_geometry,
                                    std::string &problem) {
    if (!curve_ref.is_object() || !curve_ref.contains("id") ||
        !curve_ref["id"].is_number_integer()) {
        problem = "the bend line curve reference carries no integer id";
        return false;
    }
    ProGeomitem item;
    if (ProModelitemInit((ProMdl)board, curve_ref["id"].get<int>(), PRO_CURVE, &item) !=
        PRO_TK_NO_ERROR) {
        problem = "the bend line curve id does not resolve to a PRO_CURVE";
        return false;
    }
    ProGeomitemdata *data = nullptr;
    if (ProGeomitemdataGet(&item, &data) != PRO_TK_NO_ERROR || !data) {
        problem = "the bend line curve has no readable geometry data";
        return false;
    }
    Pro3dPnt start = {}, end = {};
    const ProError line_code = data->data.p_curve_data
                                   ? ProLinedataGet(data->data.p_curve_data, start, end)
                                   : PRO_TK_BAD_INPUTS;
    ProGeomitemdataFree(&data);
    if (line_code != PRO_TK_NO_ERROR) {
        problem = "the bend line is not one straight line (ProLinedataGet=" +
                  std::to_string((int)line_code) + ")";
        return false;
    }
    const auto scale = length_scale_to_mm((ProMdl)board, inspect_length_units((ProMdl)board));
    if (!scale.known) {
        problem =
            "the model length unit cannot be converted to millimetres, so the bend line cannot "
            "name a free edge";
        return false;
    }
    J endpoints = J::array(
        {J::array({start[0] * scale.scale, start[1] * scale.scale, start[2] * scale.scale}),
         J::array({end[0] * scale.scale, end[1] * scale.scale, end[2] * scale.scale})});
    edge_geometry = {
        {"kind", "edge_geometry"}, {"endpoints_mm", endpoints}, {"tolerance_mm", tolerance}};
    // Reuse the flange resolver so the same unique-match rule and the same
    // nearest-edge diagnostics apply. A throw is turned into the caller's
    // height-route message below.
    flange_geometry_edge_id(edge_geometry);
    return true;
}

static J sheetmetal_bend_math_receipt(double angle_deg, double radius, double y_factor) {
    // FEAT-125 (MCP-11): Creo Y-factor relates to K-factor by Y = (pi/2) * K.
    // Bend allowance BA = theta_rad * (R + K * t); bend deduction BD = 2*(R+t)*tan(theta/2) - BA.
    constexpr double kPi = 3.14159265358979323846;
    const double k_factor = y_factor * 2.0 / kPi;
    const double theta_rad = angle_deg * kPi / 180.0;
    J math_block = {{"angle_deg", angle_deg},
                    {"radius_mm", radius},
                    {"y_factor", y_factor},
                    {"k_factor", k_factor}};
    double thickness = 0.0;
    if (sheetmetal_body_thickness_mm(&thickness) && thickness > 0.0) {
        const double ba = theta_rad * (radius + k_factor * thickness);
        const double ossb = (radius + thickness) * std::tan(theta_rad * 0.5);
        const double bd = 2.0 * ossb - ba;
        math_block["sheet_thickness_mm"] = thickness;
        math_block["bend_allowance_mm"] = ba;
        math_block["outside_setback_mm"] = ossb;
        math_block["bend_deduction_mm"] = bd;
    }
    return math_block;
}

static J sheetmetal_envelope_delta(const J &before_envelope, const J &after_envelope) {
    J out = {{"before", before_envelope}, {"after", after_envelope}};
    if (before_envelope.value("status", "") == "measured" &&
        after_envelope.value("status", "") == "measured") {
        J growth = J::object();
        J grown_axes = J::array();
        J shrunk_axes = J::array();
        const char *axes[] = {"x", "y", "z"};
        double fold_vec[3] = {0.0, 0.0, 0.0};
        for (int axis = 0; axis < 3; ++axis) {
            const double dmin = after_envelope.at("min")[axis].get<double>() -
                                before_envelope.at("min")[axis].get<double>();
            const double dmax = after_envelope.at("max")[axis].get<double>() -
                                before_envelope.at("max")[axis].get<double>();
            growth[axes[axis]] = {{"min", dmin}, {"max", dmax}};
            if (dmax > 0.05) {
                grown_axes.push_back(std::string("+") + axes[axis]);
                fold_vec[axis] += dmax;
            }
            if (dmin < -0.05) {
                grown_axes.push_back(std::string("-") + axes[axis]);
                fold_vec[axis] += dmin;
            }
            if (dmax < -0.05)
                shrunk_axes.push_back(std::string("+") + axes[axis]);
            if (dmin > 0.05)
                shrunk_axes.push_back(std::string("-") + axes[axis]);
        }
        out["growth_mm"] = growth;
        out["grown_axes"] = grown_axes;
        out["shrunk_axes"] = shrunk_axes;
        const double norm = std::sqrt(fold_vec[0] * fold_vec[0] + fold_vec[1] * fold_vec[1] +
                                      fold_vec[2] * fold_vec[2]);
        if (norm > 1e-6) {
            out["fold_direction_world"] =
                J::array({fold_vec[0] / norm, fold_vec[1] / norm, fold_vec[2] / norm});
        }
    }
    return out;
}

static void generic_sheetmetal_bend(const J &op) {
    // Everything is validated before a feature exists, so an unusable request
    // cannot leave a created-but-wrong bend behind.
    const bool explicit_curves = op.contains("curves") && !op.at("curves").is_null();
    if (explicit_curves) {
        if (!op.at("curves").is_array() || op.at("curves").empty())
            throw std::runtime_error(
                "sheetmetal_bend curves must be a non-empty array of curve references "
                "({kind:'curve', id:N}) forming one straight bend line");
    } else if (!op.contains("sketch") || !op.at("sketch").is_string()) {
        throw std::runtime_error(
            "sheetmetal_bend requires either curves (a curve chain bend line) or sketch "
            "(a sketch feature on the wall face containing the bend line)");
    }
    const double angle = op.at("angle_deg").get<double>();
    if (!(std::isfinite(angle) && angle > 0.0 && angle < 180.0))
        throw std::runtime_error(
            "sheetmetal_bend angle_deg must be greater than 0 and less than 180");
    const double radius = op.at("radius").get<double>();
    if (!(std::isfinite(radius) && radius > 0.0))
        throw std::runtime_error("sheetmetal_bend radius must be a number greater than 0");
    const std::string angle_type = op.value("angle_type", "external");
    if (angle_type != "internal" && angle_type != "external")
        throw std::runtime_error("sheetmetal_bend angle_type must be 'internal' or 'external'");
    const std::string radius_side = op.value("radius_side", "inside");
    if (radius_side != "inside" && radius_side != "outside")
        throw std::runtime_error("sheetmetal_bend radius_side must be 'inside' or 'outside'");
    const std::string fixed_side = op.value("fixed_side", "one");
    const std::string bend_location = op.value("bend_location", "one");
    const std::string direction = op.value("direction", "one");
    // Optional bend-end relief, same contract as sheetmetal_flange: none, rip,
    // stretch, rectangular and obround (ProSmtFlangeWall.h ProBendRlfType).
    // Everything is validated before the feature exists.
    bool relief_enabled = false, relief_side1 = false, relief_side2 = false;
    std::string relief_type = "none";
    int relief_code = PRO_BEND_RLF_NONE;
    double relief_width = 0.0, relief_depth = 0.0;
    if (op.contains("relief") && !op.at("relief").is_null()) {
        const J &relief = op.at("relief");
        relief_type = relief.value("type", "none");
        relief_code = bend_relief_type_code(relief_type);
        if (relief_code < 0)
            throw std::runtime_error(
                "sheetmetal_bend relief supports none, rip, stretch, rectangular or obround "
                "(ProBendRlfType); got " +
                relief_type);
        if (relief_code != PRO_BEND_RLF_NONE) {
            if (bend_relief_uses_dimensions(relief_code)) {
                if (!relief.contains("width") || !relief.contains("depth"))
                    throw std::runtime_error("sheetmetal_bend relief type " + relief_type +
                                             " requires width and depth in model units");
                relief_width = relief.at("width").get<double>();
                relief_depth = relief.at("depth").get<double>();
                if (!(relief_width > 0.0))
                    throw std::runtime_error(
                        "sheetmetal_bend relief width must be greater than zero");
                if (!(relief_depth >= 0.0))
                    throw std::runtime_error(
                        "sheetmetal_bend relief depth must be zero or greater");
            } else if ((relief.contains("width") && !relief.at("width").is_null()) ||
                       (relief.contains("depth") && !relief.at("depth").is_null())) {
                throw std::runtime_error("sheetmetal_bend relief type " + relief_type +
                                         " cannot carry width or depth");
            }
            const std::string ends = relief.value("ends", "both");
            if (ends == "both")
                relief_side1 = relief_side2 = true;
            else if (ends == "side1")
                relief_side1 = true;
            else if (ends == "side2")
                relief_side2 = true;
            else
                throw std::runtime_error(
                    "sheetmetal_bend relief ends must be both, side1 or side2");
            relief_enabled = true;
        }
    }

    J bend_curves = J::array();
    int sketch_feature_id = -1;
    if (explicit_curves) {
        bend_curves = op.at("curves");
    } else {
        ProFeature sketch_f = feature(op.at("sketch"));
        sketch_feature_id = sketch_f.id;
        ProFeattype sketch_type = PRO_FEAT_CURVE;
        CK(ProFeatureTypeGet(&sketch_f, &sketch_type));
        if (sketch_type != PRO_FEAT_CURVE)
            throw std::runtime_error("sheetmetal_bend sketch must name a sketch feature, not " +
                                     std::string(type_name(sketch_type)));
        // Creo 10 creates the bend but leaves it unregenerated when the bend line
        // sketch exists only in this session; the same bend on the saved and
        // reloaded sketch regenerates correctly (four live variants, including
        // both faces and a named plane). Refuse by name before any feature
        // exists so the caller gets the two-step route instead of a bare
        // regeneration failure.
        if (!op.contains("height") && created_this_job(op.at("sketch").get<std::string>()))
            throw std::runtime_error(
                "sheetmetal_bend cannot consume bend-line sketch '" +
                op.at("sketch").get<std::string>() +
                "' created in the same job: Creo 10 creates the bend but regenerates it as "
                "unregenerated while the sketch exists only in the current session. Submit the "
                "sketch in its own job, wait for it to succeed, then submit sheetmetal_bend "
                "against that saved sketch label in a second job; passing curves explicitly in "
                "the same job fails the same way.");
        bend_curves = bend_line_curves(sketch_f);
    }
    // The reference face is informational in the curve form (ProSmtBend.h Note
    // 1: PRO_E_SMT_BEND_REF_SURFACE belongs to the SKETCH / INTERNAL_LINE
    // forms). It is still validated when the caller names one, so a wrong face
    // cannot pass silently.
    int surface_id = -1;
    if (op.contains("surface") && op.at("surface").is_object()) {
        ProSelection surface = resolve(op.at("surface"));
        ProModelitem surface_item;
        CK(ProSelectionModelitemGet(surface, &surface_item));
        ProSelectionFree(&surface);
        if (surface_item.type != PRO_SURFACE)
            throw std::runtime_error(
                "sheetmetal_bend surface must resolve to a surface item; name a surface selector "
                "or an explicit {kind:'surface', id:N}");
        surface_id = surface_item.id;
    }

    // MCP-P10-02 direct fix (2026-12-05): with an explicit height the caller is
    // asking for the local free-edge fold, which Creo cannot build as a Bend.
    // Match the single straight bend-line curve to exactly one current edge and
    // delegate to the flange, so one call produces the target ear.
    if (op.contains("height") && !op.at("height").is_null()) {
        if (angle_type != "external" || radius_side != "inside")
            throw std::runtime_error(
                "sheetmetal_bend height route supports angle_type='external' and "
                "radius_side='inside' only; call sheetmetal_flange directly for another "
                "section geometry");
        if (bend_curves.size() != 1)
            throw std::runtime_error(
                "sheetmetal_bend height route requires exactly one straight bend-line curve "
                "whose endpoints match one free model edge; got " +
                std::to_string((int)bend_curves.size()) +
                " curves. Draw one line, or call sheetmetal_flange with an explicit edge.");
        bend_height_route_to_flange(op, bend_curves, angle, radius);
        return;
    }

    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE, PRO_FEAT_BEND);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op.at("label")).c_str());
    integer(root, PRO_E_SMT_BEND_FORM, PRO_SMT_BEND_FORM_ANGLE);
    ProElement line = node(root, PRO_E_SMT_BEND_LINE);
    integer(line, PRO_E_SMT_BEND_LINE_TYPE, PRO_SMT_BEND_LINE_CURVE);
    ProElement bend_curve = node(line, PRO_E_SMT_BEND_CURVE);
    curve_collection(node(bend_curve, PRO_E_STD_CURVE_COLLECTION_APPL), bend_curves);
    integer(bend_curve, PRO_E_SMT_BEND_CURVE_USE_OFFSET, PRO_B_FALSE);
    integer(root, PRO_E_SMT_BEND_FIXED_SIDE, bend_side_value(fixed_side, "fixed_side"));
    integer(root, PRO_E_SMT_BEND_LOCATION, bend_side_value(bend_location, "bend_location", true));
    integer(root, PRO_E_SMT_BEND_DIRECTION, bend_side_value(direction, "direction"));
    ProElement bend_angle = node(root, PRO_E_SMT_BEND_ANGLE);
    integer(bend_angle, PRO_E_SMT_BEND_ANGLE_TYPE,
            angle_type == "internal" ? PRO_SMT_BEND_ANGLE_INTERNAL : PRO_SMT_BEND_ANGLE_EXTERNAL);
    real(bend_angle, PRO_E_SMT_BEND_ANGLE_VALUE, angle);
    ProElement fillets = node(root, PRO_E_SMT_FILLETS);
    integer(fillets, PRO_E_SMT_FILLETS_SIDE,
            radius_side == "outside" ? PRO_BEND_RAD_OUTSIDE : PRO_BEND_RAD_INSIDE);
    real(fillets, PRO_E_SMT_FILLETS_VALUE, radius);
    if (relief_enabled) {
        ProElement relief = node(root, PRO_E_SMT_BEND_RELIEF);
        flange_relief_side(relief, PRO_E_SMT_BEND_RELIEF_SIDE1,
                           relief_side1 ? relief_code : PRO_BEND_RLF_NONE, relief_width,
                           relief_depth);
        flange_relief_side(relief, PRO_E_SMT_BEND_RELIEF_SIDE2,
                           relief_side2 ? relief_code : PRO_BEND_RLF_NONE, relief_width,
                           relief_depth);
    }
    ProElement dev = node(root, PRO_E_SMT_DEV_LEN_CALCULATION);
    integer(dev, PRO_E_SMT_DEV_LEN_SOURCE, PRO_DVL_SRC_FEAT_YF_ONLY);
    // 2026-12-04 P08 probe: writing only the Y-factor VALUE left Creo at
    // PRO_FACTOR_NOT_DEFINED, so the bend used no developed-length allowance
    // (the ear came out 3.14 mm = the R1/t2 allowance too long). The factor
    // TYPE is mandatory beside the value (ProSmtFlangeWall.h ProDvlLenFactor).
    ProElement y_factor = node(dev, PRO_E_SMT_DEV_LEN_Y_FACTOR);
    integer(y_factor, PRO_E_SMT_DEV_LEN_Y_FACTOR_TYPE, PRO_FACTOR_Y);
    real(y_factor, PRO_E_SMT_DEV_LEN_Y_FACTOR_VALUE, op.value("y_factor", 0.5));
    log("BEND_REQUEST line=curve explicit_curves=%d curve_count=%d surface_id=%d fixed_side=%s "
        "location=%s direction=%s angle=%.6f type=%s radius=%.6f radius_side=%s\n",
        explicit_curves ? 1 : 0, (int)bend_curves.size(), surface_id, fixed_side.c_str(),
        bend_location.c_str(), direction.c_str(), angle, angle_type.c_str(), radius,
        radius_side.c_str());
    const J before_envelope = sheetmetal_bend_envelope((ProSolid)board);
    ProFeature f = create(root);
    const ProError regen_code = ProSolidRegenerate((ProSolid)board, PRO_REGEN_NO_FLAGS);
    ProElementFree(&root);
    // MCP-P10-02 (2026-12-05): a Bend created on a local line whose sheet is
    // still connected around both line ends regenerates as unregenerated. The
    // shared health check only names the status, so diagnose it here while the
    // feature and the pre-bend envelope still exist and publish the actionable
    // cause instead of leaving the caller with "unregenerated".
    if (regen_code != PRO_TK_NO_ERROR || !feature_is_healthy_active(&f)) {
        ProFeatStatus status = PRO_FEAT_INVALID;
        const ProError status_code = ProFeatureStatusGet(&f, &status);
        J diag = {
            {"failure_reason",
             regen_code != PRO_TK_NO_ERROR ? "bend_regeneration_failed" : "bend_unregenerated"},
            {"regeneration_query_code", (int)regen_code},
            {"feature_status", (int)status},
            {"feature_status_name", status == PRO_FEAT_UNREGENERATED ? "unregenerated" : "other"},
            {"status_query_code", (int)status_code},
            {"bend_line_curve_count", (int)bend_curves.size()},
            {"angle_deg", angle},
            {"radius_mm", radius},
            {"fixed_side", fixed_side},
            {"bend_location", bend_location},
            {"direction", direction},
            {"before_envelope", before_envelope},
            {"explanation",
             "Creo created the Bend feature but could not regenerate it. A local bend "
             "line only folds when the sheet is separated along the line: material "
             "remaining connected around both line ends keeps the bend unregenerated. "
             "Add a through relief/closed cutout at the line ends (or enclose the line "
             "in a sheetmetal_split_area), widen the bend line to a free edge, or use "
             "sheetmetal_flange on a free edge."}};
        if (sketch_feature_id >= 0) {
            diag["sketch"] = op.at("sketch");
            diag["sketch_feature_id"] = sketch_feature_id;
        }
        stage_operation_result({{"bend_failure", diag}});
        throw std::runtime_error(
            "sheetmetal_bend created Bend feature #" + std::to_string(f.id) + " ('" +
            op.at("label").get<std::string>() +
            "') but regeneration left it unregenerated (feature_status=" +
            std::to_string((int)status) +
            ", regeneration_query_code=" + std::to_string((int)regen_code) +
            "). A local bend line needs the sheet separated at both line ends: add a through "
            "relief or closed cutout crossing the line ends (or enclose the line in a "
            "sheetmetal_split_area), widen the line to a free edge, or use sheetmetal_flange "
            "on a free edge; evidence is in operations[" +
            std::to_string(operation_position) + "].bend_failure");
    }
    // Creo fills omitted relief elements with part defaults, so a requested notch
    // is read back from the created feature and the written type/width/depth must
    // persist; a silent reset is a failure, not a success with a stale echo.
    J relief_receipt = nullptr;
    if (relief_enabled) {
        ProElement tree = nullptr;
        if (ProFeatureElemtreeExtract(&f, nullptr, PRO_FEAT_EXTRACT_NO_OPTS, &tree) !=
            PRO_TK_NO_ERROR)
            throw std::runtime_error(
                "sheetmetal_bend relief could not be read back from the created feature; the "
                "bend was rolled back instead of reporting an unverified notch");
        ProElement relief_node = get_path(tree, J::array({PRO_E_SMT_BEND_RELIEF}));
        J sides = J::array();
        for (int index = 0; index < 2; ++index) {
            const bool enabled = index ? relief_side2 : relief_side1;
            const int side_id = index ? PRO_E_SMT_BEND_RELIEF_SIDE2 : PRO_E_SMT_BEND_RELIEF_SIDE1;
            J echo = flange_relief_side_echo(relief_node, side_id);
            const int expected_type = enabled ? relief_code : PRO_BEND_RLF_NONE;
            bool persisted = echo.at("type").get<int>() == expected_type;
            if (enabled && bend_relief_uses_dimensions(relief_code))
                persisted = persisted &&
                            echo.at("depth_type").get<int>() == PRO_BEND_RLF_DEPTH_BLIND &&
                            fabs(echo.at("width_mm").get<double>() - relief_width) <= 1e-6 &&
                            fabs(echo.at("depth_mm").get<double>() - relief_depth) <= 1e-6;
            if (!persisted) {
                ProElementFree(&tree);
                throw std::runtime_error(
                    "sheetmetal_bend relief did not persist into the created feature (" +
                    std::string(index ? "side2" : "side1") + "): " + echo.dump() + "; requested " +
                    relief_type + " width=" + std::to_string(relief_width) +
                    " depth=" + std::to_string(relief_depth));
            }
            echo["side"] = index ? "side2" : "side1";
            sides.push_back(echo);
        }
        ProElementFree(&tree);
        relief_receipt = {{"type", relief_type}, {"sides", sides}};
        if (bend_relief_uses_dimensions(relief_code)) {
            relief_receipt["width_mm"] = relief_width;
            relief_receipt["depth_type"] = "blind";
            relief_receipt["depth_mm"] = relief_depth;
        }
    }
    const J after_envelope = sheetmetal_bend_envelope((ProSolid)board);
    J envelope = sheetmetal_envelope_delta(before_envelope, after_envelope);
    const J bend_math = sheetmetal_bend_math_receipt(angle, radius, op.value("y_factor", 0.5));
    const bool dry_run = op.value("dry_run", false);
    if (dry_run) {
        log("BEND_DRY_RUN deleting temporary bend feature_id=%d\n", f.id);
        delete_feature_quiet(f.id);
        ProSolidRegenerate((ProSolid)board, PRO_REGEN_NO_FLAGS);
    }
    J bend_effect = {{"before_bbox_mm", before_envelope},
                     {"after_bbox_mm", after_envelope},
                     {"growth_mm", envelope.value("growth_mm", J::object())},
                     {"grown_axes", envelope.value("grown_axes", J::array())},
                     {"shrunk_axes", envelope.value("shrunk_axes", J::array())}};
    if (envelope.contains("fold_direction_world"))
        bend_effect["fold_direction_world"] = envelope.at("fold_direction_world");
    J bend_receipt = {{"bend_line_type", "curve"},
                      {"curves", bend_curves},
                      {"fixed_side", fixed_side},
                      {"bend_location", bend_location},
                      {"direction", direction},
                      {"angle_deg", angle},
                      {"angle_type", angle_type},
                      {"radius_mm", radius},
                      {"radius_side", radius_side},
                      {"dry_run", dry_run},
                      {"envelope", envelope},
                      {"bend_effect", bend_effect},
                      {"bend_allowance", bend_math},
                      {"side_semantics",
                       "fixed_side / bend_location / direction are the native ProBendSide enum; "
                       "compare bend_effect.fold_direction_world and envelope.growth_mm with the "
                       "intended fold, or probe with dry_run=true before committing"}};
    if (bend_math.contains("bend_allowance_mm")) {
        bend_receipt["bend_allowance_mm"] = bend_math.at("bend_allowance_mm");
        bend_receipt["bend_deduction_mm"] = bend_math.at("bend_deduction_mm");
        bend_receipt["k_factor"] = bend_math.at("k_factor");
    }
    if (dry_run)
        bend_receipt["feature_deleted_after_probe"] = true;
    if (sketch_feature_id >= 0) {
        bend_receipt["sketch"] = op.at("sketch");
        bend_receipt["sketch_feature_id"] = sketch_feature_id;
        bend_receipt["curves_derived_from_sketch"] = true;
    }
    if (surface_id >= 0)
        bend_receipt["surface_id"] = surface_id;
    if (!relief_receipt.is_null())
        bend_receipt["relief"] = relief_receipt;
    if (!dry_run)
        remember(op, f, {{"bend", bend_receipt}});
    stage_operation_result({{"op", "sheetmetal_bend"}, {"bend", bend_receipt}});
}
// FEAT-119 (gap 5.1): the regular rip (Creo Sheetmetal "Regular Rip",
// PRO_FEAT_RIP + PRO_SMT_RIP_REGULAR). The sketched bend delivered above folds
// every connected side of its line; the 2026-12-04 P08 rebuild needs a local
// fold, so the sheet has to be torn along a sketch section first. The documented
// tree (ProSmtRegularRip.h) is a section reference, the projection normal
// (ProSmtCutNormDir), the projection side (ProSmtProjDir) and the material
// direction (ProSketchRipMatSide), plus one selected body. The section is a
// saved sketch feature because a same-job section regenerates unregenerated in
// Creo 10 (the bend hit the same boundary), so it is refused by name first.
static void generic_sheetmetal_rip(const J &op) {
    if (!op.contains("sketch") || !op.at("sketch").is_string())
        throw std::runtime_error(
            "sheetmetal_rip requires sketch (a saved rip-line sketch feature)");
    const std::string normal_dir = op.value("normal_dir", "green");
    if (normal_dir != "green" && normal_dir != "white")
        throw std::runtime_error("sheetmetal_rip normal_dir must be 'green' (driven surface) or "
                                 "'white' (offset surface); got '" +
                                 normal_dir + "'");
    const std::string projection = op.value("projection", "one");
    if (projection != "one" && projection != "two")
        throw std::runtime_error(
            "sheetmetal_rip projection must be 'one' or 'two' (ProSmtProjDir); 'both' is "
            "refused because the 2026-12-04 Creo 10 probe created the rip but regenerated it "
            "unregenerated (status 6), while 'one' regenerated on the same section; got '" +
            projection + "'");
    const std::string material_side = op.value("material_side", "one");
    if (material_side != "one" && material_side != "two")
        throw std::runtime_error(
            "sheetmetal_rip material_side must be 'one' or 'two' (ProSketchRipMatSide); got '" +
            material_side + "'");
    ProFeature sketch_f = feature(op.at("sketch"));
    ProFeattype sketch_type = PRO_FEAT_CURVE;
    CK(ProFeatureTypeGet(&sketch_f, &sketch_type));
    if (sketch_type != PRO_FEAT_CURVE)
        throw std::runtime_error("sheetmetal_rip sketch must name a sketch feature, not " +
                                 std::string(type_name(sketch_type)));
    if (created_this_job(op.at("sketch").get<std::string>()))
        throw std::runtime_error(
            "sheetmetal_rip cannot consume rip-line sketch '" + op.at("sketch").get<std::string>() +
            "' created in the same job: Creo 10 creates the rip but regenerates it as "
            "unregenerated while the section exists only in the current session. Submit the "
            "sketch in its own job, wait for it to succeed, then submit sheetmetal_rip against "
            "that saved sketch label in a second job.");
    // The element tree needs exactly one selected body (ProSmtSplitArea.h note
    // 6). Omitted, the resolver picks the current default body; an explicit
    // reference is validated to be a body before a feature exists.
    ProSelection body_sel = op.contains("body") && op.at("body").is_object()
                                ? resolve(op.at("body"))
                                : resolve({{"kind", "body"}});
    ProModelitem body_item;
    CK(ProSelectionModelitemGet(body_sel, &body_item));
    if (body_item.type != PRO_BODY) {
        ProSelectionFree(&body_sel);
        throw std::runtime_error("sheetmetal_rip body must resolve to a body item, not " +
                                 std::string(type_name(body_item.type)));
    }
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE, PRO_FEAT_RIP);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op.at("label")).c_str());
    integer(root, PRO_E_SMT_RIP_TYPE, PRO_SMT_RIP_REGULAR);
    ProSelection sketch_sel = selection(sketch_f.id, PRO_FEATURE);
    ref(node(root, PRO_E_STD_SECTION), PRO_E_SEC_USE_SKETCH, sketch_sel);
    ProSelectionFree(&sketch_sel);
    integer(root, PRO_E_SMT_CUT_NORMAL_DIR,
            normal_dir == "white" ? PRO_SMT_CUT_DRVSIDE_WHITE : PRO_SMT_CUT_DRVSIDE_GREEN);
    integer(root, PRO_E_SMT_PROJ_DIR,
            projection == "two" ? PRO_SMT_PROJ_DIR_TWO : PRO_SMT_PROJ_DIR_ONE);
    integer(root, PRO_E_STD_MATRLSIDE,
            material_side == "one" ? PRO_SKETCHRIP_MATSIDE_ONE : PRO_SKETCHRIP_MATSIDE_TWO);
    ProElement body_element = node(root, PRO_E_BODY);
    integer(body_element, PRO_E_BODY_USE, PRO_BODY_USE_SELECTED);
    ref(body_element, PRO_E_BODY_SELECT, body_sel);
    const int body_id = body_item.id;
    ProSelectionFree(&body_sel);
    log("RIP_REQUEST sketch=%s sketch_id=%d normal=%s projection=%s material_side=%s body=%d\n",
        op.at("sketch").get<std::string>().c_str(), sketch_f.id, normal_dir.c_str(),
        projection.c_str(), material_side.c_str(), body_id);
    ProFeature f = create(root);
    CK(ProSolidRegenerate((ProSolid)board, PRO_REGEN_NO_FLAGS));
    ProElementFree(&root);
    // A rip removes no material, so the receipt states that explicitly instead
    // of publishing a geometry delta that would read like a cut.
    J rip_receipt = {{"rip_type", "regular"},
                     {"sketch", op.at("sketch")},
                     {"sketch_feature_id", sketch_f.id},
                     {"normal_dir", normal_dir},
                     {"projection", projection},
                     {"material_side", material_side},
                     {"body_id", body_id},
                     {"material_removed", false},
                     {"note",
                      "a regular rip tears the sheet along the section without removing "
                      "material; the section must reach a sheet edge at both ends, and a bend "
                      "submitted on the torn line regenerates unregenerated (the tear removes "
                      "the material the bend needs), so a rip is relief rather than a local-bend "
                      "precursor"}};
    remember(op, f, {{"rip", rip_receipt}});
    stage_operation_result({{"op", "sheetmetal_rip"}, {"rip", rip_receipt}});
}

// FEAT-119 (gap 5.1, local bend): sheet metal split area (Creo "Split Area",
// PRO_FEAT_DEFORM_AREA). The regular rip above must reach a sheet edge at both
// ends, so it cannot isolate an interior tab; the split area is the documented
// route that divides one wall into separate areas (ProSmtSplitArea.h) and is
// the remaining candidate for a local bend. The tree takes a saved sketch
// section, the projection normal (ProSmtCutNormDir), the projection side
// (ProSmtProjDir one/two/both), the area direction (ProSplitAreaMatSide one/two)
// and exactly one selected body. It is validated before any feature exists.
static void generic_sheetmetal_split_area(const J &op) {
    if (!op.contains("sketch") || !op.at("sketch").is_string())
        throw std::runtime_error(
            "sheetmetal_split_area requires sketch (a saved split-area sketch feature)");
    const std::string normal_dir = op.value("normal_dir", "green");
    if (normal_dir != "green" && normal_dir != "white")
        throw std::runtime_error(
            "sheetmetal_split_area normal_dir must be 'green' (driven surface) or 'white' "
            "(offset surface); got '" +
            normal_dir + "'");
    const std::string projection = op.value("projection", "both");
    if (projection != "one" && projection != "two" && projection != "both")
        throw std::runtime_error(
            "sheetmetal_split_area projection must be 'one', 'two' or 'both' (ProSmtProjDir); "
            "got '" +
            projection + "'");
    const std::string material_side = op.value("material_side", "one");
    if (material_side != "one" && material_side != "two")
        throw std::runtime_error("sheetmetal_split_area material_side must be 'one' or 'two' "
                                 "(ProSplitAreaMatSide); got '" +
                                 material_side + "'");
    ProFeature sketch_f = feature(op.at("sketch"));
    ProFeattype sketch_type = PRO_FEAT_CURVE;
    CK(ProFeatureTypeGet(&sketch_f, &sketch_type));
    if (sketch_type != PRO_FEAT_CURVE)
        throw std::runtime_error("sheetmetal_split_area sketch must name a sketch feature, not " +
                                 std::string(type_name(sketch_type)));
    if (created_this_job(op.at("sketch").get<std::string>()))
        throw std::runtime_error(
            "sheetmetal_split_area cannot consume split-area sketch '" +
            op.at("sketch").get<std::string>() +
            "' created in the same job: Creo 10 regenerates a same-job section as unregenerated. "
            "Submit the sketch in its own job, wait for it to succeed, then submit "
            "sheetmetal_split_area against that saved sketch label in a second job.");
    ProSelection body_sel = op.contains("body") && op.at("body").is_object()
                                ? resolve(op.at("body"))
                                : resolve({{"kind", "body"}});
    ProModelitem body_item;
    CK(ProSelectionModelitemGet(body_sel, &body_item));
    if (body_item.type != PRO_BODY) {
        ProSelectionFree(&body_sel);
        throw std::runtime_error("sheetmetal_split_area body must resolve to a body item, not " +
                                 std::string(type_name(body_item.type)));
    }
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE, PRO_FEAT_DEFORM_AREA);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op.at("label")).c_str());
    ProSelection sketch_sel = selection(sketch_f.id, PRO_FEATURE);
    ref(node(root, PRO_E_STD_SECTION), PRO_E_SEC_USE_SKETCH, sketch_sel);
    ProSelectionFree(&sketch_sel);
    integer(root, PRO_E_SMT_CUT_NORMAL_DIR,
            normal_dir == "white" ? PRO_SMT_CUT_DRVSIDE_WHITE : PRO_SMT_CUT_DRVSIDE_GREEN);
    integer(root, PRO_E_SMT_PROJ_DIR,
            projection == "one"   ? PRO_SMT_PROJ_DIR_ONE
            : projection == "two" ? PRO_SMT_PROJ_DIR_TWO
                                  : PRO_SMT_PROJ_DIR_BOTH);
    integer(root, PRO_E_STD_MATRLSIDE,
            material_side == "one" ? PRO_SPLITAREA_MATSIDE_ONE : PRO_SPLITAREA_MATSIDE_TWO);
    ProElement body_element = node(root, PRO_E_BODY);
    integer(body_element, PRO_E_BODY_USE, PRO_BODY_USE_SELECTED);
    ref(body_element, PRO_E_BODY_SELECT, body_sel);
    const int body_id = body_item.id;
    ProSelectionFree(&body_sel);
    log("SPLIT_AREA_REQUEST sketch=%s sketch_id=%d normal=%s projection=%s material_side=%s "
        "body=%d\n",
        op.at("sketch").get<std::string>().c_str(), sketch_f.id, normal_dir.c_str(),
        projection.c_str(), material_side.c_str(), body_id);
    ProFeature f = create(root);
    CK(ProSolidRegenerate((ProSolid)board, PRO_REGEN_NO_FLAGS));
    ProElementFree(&root);
    J receipt = {{"area_type", "split"},
                 {"sketch", op.at("sketch")},
                 {"sketch_feature_id", sketch_f.id},
                 {"normal_dir", normal_dir},
                 {"projection", projection},
                 {"material_side", material_side},
                 {"body_id", body_id},
                 {"material_removed", false},
                 {"note",
                  "a split area divides the wall's deform areas without removing material; a "
                  "bend submitted after it is the test of whether the fold became local"}};
    remember(op, f, {{"split_area", receipt}});
    stage_operation_result({{"op", "sheetmetal_split_area"}, {"split_area", receipt}});
}

// DEV-051 T11 / FEAT-014: bend-end relief. The Creo 12.4 SDK exposes one relief
// compound per bend end (ProSmtFlangeWall.h PRO_E_SMT_BEND_RELIEF_SIDE1/SIDE2)
// with PRO_BEND_RLF_NONE/RIP/STRETCH/RECTANGULAR/OBROUND/PARAM. Only the pre-T11
// tree (both ends NONE) and a rectangular notch with an explicit blind width and
// depth are implemented. Width and depth stay absolute model units and are never
// scaled by the sheet thickness; corner relief, miter cuts and edge rips exist in
// the SDK but are deliberately absent here, so nothing is guessed from the edge
// or corner geometry.
struct FlangeReliefRequest {
    std::string type = "none";
    int type_code = PRO_BEND_RLF_NONE;
    std::string ends = "both";
    double width = 0;
    double depth = 0;
    bool side1 = false;
    bool side2 = false;
};

static FlangeReliefRequest flange_relief_request(const J &op) {
    FlangeReliefRequest request;
    if (!op.contains("relief") || op.at("relief").is_null())
        return request;
    const J &relief = op.at("relief");
    if (!relief.is_object())
        throw std::runtime_error("relief must be an object");
    request.type = relief.value("type", "none");
    request.ends = relief.value("ends", "both");
    request.type_code = bend_relief_type_code(request.type);
    if (request.type_code < 0)
        throw std::runtime_error("Unsupported sheetmetal flange relief type: " + request.type +
                                 " (supported: none, rip, stretch, rectangular, obround)");
    if (request.type_code == PRO_BEND_RLF_NONE) {
        if ((relief.contains("width") && !relief.at("width").is_null()) ||
            (relief.contains("depth") && !relief.at("depth").is_null()))
            throw std::runtime_error("relief type none cannot carry width or depth");
        if (request.ends != "both")
            throw std::runtime_error("relief type none has no ends to select");
        return request;
    }
    if (bend_relief_uses_dimensions(request.type_code)) {
        if (!relief.contains("width") || !relief.contains("depth"))
            throw std::runtime_error("relief type " + request.type +
                                     " requires width and depth in model units");
        request.width = relief.at("width").get<double>();
        request.depth = relief.at("depth").get<double>();
        if (!(request.width > 0))
            throw std::runtime_error("relief width must be greater than zero");
        if (!(request.depth >= 0))
            throw std::runtime_error("relief depth must be zero or greater");
    } else if ((relief.contains("width") && !relief.at("width").is_null()) ||
               (relief.contains("depth") && !relief.at("depth").is_null())) {
        throw std::runtime_error("relief type " + request.type + " cannot carry width or depth");
    }
    if (request.ends == "both")
        request.side1 = request.side2 = true;
    else if (request.ends == "side1")
        request.side1 = true;
    else if (request.ends == "side2")
        request.side2 = true;
    else
        throw std::runtime_error("relief ends must be both, side1 or side2");
    return request;
}

// FEAT-014 2026-11-06: the miter-cut route for a wall whose attachment-edge ends
// meet existing bends. ProSmtFlangeWall.h exposes PRO_E_SMT_MTR_CUTS on the same
// wall feature, so the cut is requested together with the flange instead of a
// separate ProSmtCornerRelief feature. Width/offset are written as BLIND
// (PRO_DIM_ENTER) so the literal value in model units is stored: the first live
// run wrote GAP, and Creo reset both types to PARAM with values 0, so GAP is not
// a literal-length type in this context. The live geometry meaning of the value
// is measured by the box driver before any capability is claimed.
struct FlangeMiterRequest {
    bool requested = false;
    double width = 0;
    double offset = 0;
};

static FlangeMiterRequest flange_miter_request(const J &op) {
    FlangeMiterRequest request;
    if (!op.contains("miter_cuts") || op.at("miter_cuts").is_null())
        return request;
    const J &miter = op.at("miter_cuts");
    if (!miter.is_object())
        throw std::runtime_error("miter_cuts must be an object with width and optional offset");
    if (miter.contains("type") && miter.at("type") != "gap")
        throw std::runtime_error("Unsupported sheetmetal flange miter_cuts type: " +
                                 miter.at("type").dump() + " (supported: gap)");
    request.requested = true;
    if (!miter.contains("width"))
        throw std::runtime_error("miter_cuts requires width in model units");
    request.width = miter.at("width").get<double>();
    request.offset = miter.contains("offset") ? miter.at("offset").get<double>() : request.width;
    if (!(request.width > 0))
        throw std::runtime_error("miter_cuts width must be greater than zero");
    if (!(request.offset >= 0))
        throw std::runtime_error("miter_cuts offset must be zero or greater");
    return request;
}

static void flange_relief_expect(const char *name, const J &side, bool enabled,
                                 const FlangeReliefRequest &request) {
    int expected_type = enabled ? request.type_code : PRO_BEND_RLF_NONE;
    int type = side.at("type").get<int>();
    bool ok = type == expected_type;
    if (ok && enabled && bend_relief_uses_dimensions(request.type_code)) {
        ok = side.at("depth_type").get<int>() == PRO_BEND_RLF_DEPTH_BLIND &&
             fabs(side.at("width_mm").get<double>() - request.width) <= 1e-6 &&
             fabs(side.at("depth_mm").get<double>() - request.depth) <= 1e-6;
    }
    if (ok)
        return;
    throw std::runtime_error(
        "flange relief did not persist into the created feature: " + std::string(name) +
        " recorded type=" + std::to_string(type) +
        " width=" + std::to_string(side.at("width_mm").get<double>()) +
        " depth_type=" + std::to_string(side.at("depth_type").get<int>()) +
        " depth=" + std::to_string(side.at("depth_mm").get<double>()) + "; requested " +
        (enabled ? request.type : "none") + " width=" + std::to_string(request.width) +
        " depth=" + std::to_string(request.depth));
}

// FEAT-014: Creo fills omitted tree elements with defaults, so the miter section is
// read back out of the created feature and the request-vs-created comparison fails
// the feature when the written values did not persist. KEEP_DEF_AREAS is left
// unset on purpose (the SDK marks it optional); the echo records what Creo stored
// so a default it applies is visible instead of guessed.
static J flange_miter_echo(ProElement miter) {
    int add = -1, width_type = -1, offset_type = -1;
    double width = 0, offset = 0;
    CK(ProElementIntegerGet(get_path(miter, J::array({PRO_E_SMT_MTR_CUTS_ADD})), nullptr, &add));
    CK(ProElementIntegerGet(
        get_path(miter, J::array({PRO_E_SMT_MTR_CUTS_WIDTH, PRO_E_SMT_MTR_CUTS_WIDTH_TYPE})),
        nullptr, &width_type));
    CK(ProElementDoubleGet(
        get_path(miter, J::array({PRO_E_SMT_MTR_CUTS_WIDTH, PRO_E_SMT_MTR_CUTS_WIDTH_VAL})),
        nullptr, &width));
    CK(ProElementIntegerGet(
        get_path(miter, J::array({PRO_E_SMT_MTR_CUTS_OFFSET, PRO_E_SMT_MTR_CUTS_OFFSET_TYPE})),
        nullptr, &offset_type));
    CK(ProElementDoubleGet(
        get_path(miter, J::array({PRO_E_SMT_MTR_CUTS_OFFSET, PRO_E_SMT_MTR_CUTS_OFFSET_VAL})),
        nullptr, &offset));
    return {{"add", add},
            {"width_type", width_type},
            {"width_mm", width},
            {"offset_type", offset_type},
            {"offset_mm", offset}};
}

static void flange_miter_expect(const J &echo, const FlangeMiterRequest &request) {
    if (echo.at("add").get<int>() == PRO_B_TRUE &&
        echo.at("width_type").get<int>() == PRO_MITER_CUT_WIDTH_TYPE_BLIND &&
        echo.at("offset_type").get<int>() == PRO_MITER_CUT_OFFSET_TYPE_BLIND &&
        fabs(echo.at("width_mm").get<double>() - request.width) <= 1e-6 &&
        fabs(echo.at("offset_mm").get<double>() - request.offset) <= 1e-6)
        return;
    throw std::runtime_error("flange miter cuts did not persist into the created feature: add=" +
                             std::to_string(echo.at("add").get<int>()) +
                             " width_type=" + std::to_string(echo.at("width_type").get<int>()) +
                             " width=" + std::to_string(echo.at("width_mm").get<double>()) +
                             " offset_type=" + std::to_string(echo.at("offset_type").get<int>()) +
                             " offset=" + std::to_string(echo.at("offset_mm").get<double>()) +
                             "; requested gap width=" + std::to_string(request.width) +
                             " offset=" + std::to_string(request.offset));
}

// DEV-051 T11 2026-10-30: the only measured value here stays the part thickness; the
// corner run and the two comparisons are request arithmetic against the T05 overlap
// bound ((height - radius) x thickness^2 at a shared corner), not native geometry.
static J flange_relief_record(const J &op, const FlangeReliefRequest &request) {
    J sides = J::array();
    for (int index = 0; index < 2; index++) {
        bool enabled = index ? request.side2 : request.side1;
        J row = {{"side", index ? "side2" : "side1"},
                 {"relief_type", enabled ? request.type : "none"}};
        if (enabled && bend_relief_uses_dimensions(request.type_code)) {
            row["width_mm"] = request.width;
            row["depth_type"] = "blind";
            row["depth_mm"] = request.depth;
        }
        sides.push_back(row);
    }
    double thickness = 0;
    bool thickness_known = part_thickness_read(&thickness);
    bool enabled = request.side1 || request.side2;
    double guard_extent = op.value("op", "") == "sheetmetal_flange_profile"
                              ? op.at("profile_guard_extent_mm").get<double>()
                              : op.at("height").get<double>();
    double corner_run = std::max(0.0, guard_extent - op["radius"].get<double>());
    return {{"type", request.type},
            {"ends", request.ends},
            {"sides", sides},
            {"part_thickness_mm", thickness_known ? J(thickness) : J()},
            {"corner_overlap_run_mm", corner_run},
            {"width_at_least_thickness",
             thickness_known && enabled ? J(request.width >= thickness) : J()},
            {"depth_covers_corner_run", enabled ? J(request.depth >= corner_run) : J()}};
}

// DEV-052 N05: forward declaration - the failing create path records the same
// edge forensics as the unhealthy-feature path below.
static J flange_edge_forensics(const J &op);

// DEV-051 T05/T11: a flange wall can only attach to an edge that borders a
// sheetmetal face, so record Creo's own sheetmetal typing of the body's surfaces and
// the attachment edge's sheetmetal contour code next to the element trees.
// DEV-052 N05: staged forensics must stay bounded. Every surface is still logged
// above; the staged record carries at most this many rows.
static const int FLANGE_EVIDENCE_MAX_SURFACES = 64;
static ProError smt_surface_type_cb(ProSurface s, ProError status, ProAppData data) {
    if (status)
        return PRO_TK_NO_ERROR;
    J *out = (J *)data;
    int id = -1;
    ProSurfaceIdGet(s, &id);
    ProSmtSurfType type = PRO_SMT_SURF_NON_SMT;
    ProError code = ProSmtSurfaceTypeGet((ProPart)board, s, &type);
    log("FLANGE_BODY_SURFACE id=%d smt_type=%d code=%d\n", id, (int)type, code);
    if (out->size() < FLANGE_EVIDENCE_MAX_SURFACES)
        out->push_back({{"id", id}, {"smt_type", (int)type}, {"code", code}});
    return PRO_TK_NO_ERROR;
}
// R10: resolves both edge reference shapes; defined with the geometry matcher
// below, declared here because the flange evidence helpers resolve first.
static ProSelection resolve_flange_edge(const J &edge_ref);
static void flange_attachment_evidence(const J &op, J *evidence) {
    try {
        ProSelection sel = resolve_flange_edge(op["edge"]);
        ProModelitem item;
        CK(ProSelectionModelitemGet(sel, &item));
        ProSelectionFree(&sel);
        ProEdge edge;
        CK(ProEdgeInit((ProSolid)board, item.id, &edge));
        ProEdge *contour = nullptr;
        ProError code = ProSmtedgeContourGet((ProPart)board, edge, &contour);
        int count = 0;
        if (!code) {
            CK(ProArraySizeGet((ProArray)contour, &count));
            ProArrayFree((ProArray *)&contour);
        }
        log("FLANGE_ATTACH_EDGE id=%d smt_contour_code=%d contour=%d\n", item.id, code, count);
        (*evidence)["attachment_edge"] = {
            {"id", item.id}, {"smt_edge_contour_code", code}, {"smt_edge_contour_count", count}};
    } catch (ProError code) {
        log("FLANGE_ATTACH_EDGE_FAILED=%d\n", code);
        (*evidence)["attachment_edge"] = {{"edge_error", code}};
    }
    try {
        auto body = active_body();
        J types = J::array();
        ProError code = ProSolidBodySurfaceVisit(&body, smt_surface_type_cb, &types);
        log("FLANGE_BODY_SURFACES code=%d count=%d\n", code, (int)types.size());
        (*evidence)["body_surface_code"] = code;
        (*evidence)["body_surfaces"] = types;
    } catch (ProError code) {
        log("FLANGE_BODY_SURFACES_FAILED=%d\n", code);
        (*evidence)["body_surface_code"] = code;
    }
}
// DEV-051 T05/T11 evidence: Creo answers the flange create with a bare -1
// (PRO_TK_GENERAL_ERROR) and an empty ProFeature error list, so neither the code nor
// the element errors name the rejected element. On the failing path only, this records
// both sides of the comparison the card asks for:
//   flange_attempt.xml  - the tree this implementation builds, before create;
//   flange_expected.xml - the tree Creo itself completes for a minimal incomplete
//                         flange feature (PRO_FEAT_CR_INCOMPLETE_FEAT + extract).
// Both files go to the job output directory and their paths, with every raw code, are
// staged into the failed operation record so the MCP result carries them. The probe
// feature is deleted again; a probe failure is logged and never replaces the original
// create error.
static void flange_tree_evidence(ProElement attempted, const J &op) {
    J evidence = J::object();
    flange_attachment_evidence(op, &evidence);
    try {
        evidence["edge_forensics"] = flange_edge_forensics(op);
    } catch (...) {
        log("FLANGE_EDGE_FORENSICS_FAILED=exception\n");
        evidence["edge_forensics"] = J();
    }
    auto dump = [&](ProElement root, const std::wstring &name, const std::string &key) {
        ProPath output;
        path(output, generic_job + L"\\output\\" + name);
        ProError code = ProElemtreeWrite(root, PRO_ELEMTREE_XML, output);
        log("FLANGE_TREE_%s code=%d file=%s\n", key.c_str(), code, utf8(output).c_str());
        evidence[key] = {{"code", code}, {"file", utf8(output)}};
    };
    dump(attempted, L"flange_attempt.xml", "attempted");
    ProElement probe = nullptr;
    try {
        probe = node(nullptr, PRO_E_FEATURE_TREE);
        integer(probe, PRO_E_FEATURE_TYPE, PRO_FEAT_WALL);
        integer(probe, PRO_E_SMT_WALL_TYPE, PRO_SMT_WALL_TYPE_FLANGE);
        integer(probe, PRO_E_SMT_FLANGE_TYPE, PRO_FLANGE_WALL_TYPE_2D_SWEPT);
        text(probe, PRO_E_STD_FEATURE_NAME,
             wide(op["label"].get<std::string>() + "_probe").c_str());
        ProFeature incomplete = create(probe, PRO_FEAT_CR_INCOMPLETE_FEAT);
        CK(ProElementFree(&probe));
        probe = nullptr;
        evidence["probe_feature_id"] = incomplete.id;
        ProElement expected = nullptr;
        ProError extracted =
            ProFeatureElemtreeExtract(&incomplete, nullptr, PRO_FEAT_EXTRACT_NO_OPTS, &expected);
        log("FLANGE_TREE_EXTRACT_INCOMPLETE_FEAT=%d\n", extracted);
        evidence["extract_code"] = extracted;
        if (!extracted && expected) {
            dump(expected, L"flange_expected.xml", "expected");
            ProFeatureElemtreeFree(&incomplete, expected);
        }
        ProIntlist ids = nullptr;
        CK(ProArrayAlloc(1, sizeof(int), 1, (ProArray *)&ids));
        ids[0] = incomplete.id;
        ProFeatureDeleteOptions *options = nullptr;
        CK(ProArrayAlloc(1, sizeof(ProFeatureDeleteOptions), 1, (ProArray *)&options));
        options[0] = PRO_FEAT_DELETE_NO_OPTS;
        ProError removed =
            ProFeatureWithoptionsDelete((ProSolid)board, ids, options, PRO_REGEN_NO_FLAGS);
        ProArrayFree((ProArray *)&ids);
        ProArrayFree((ProArray *)&options);
        log("FLANGE_TREE_PROBE_DELETE=%d\n", removed);
        evidence["probe_delete_code"] = removed;
    } catch (ProError code) {
        log("FLANGE_TREE_PROBE_FAILED=%d\n", code);
        evidence["probe_error"] = code;
        if (probe)
            ProElementFree(&probe);
    } catch (...) {
        log("FLANGE_TREE_PROBE_FAILED=exception\n");
        evidence["probe_error"] = "exception";
        if (probe)
            ProElementFree(&probe);
    }
    // DEV-052 N06: stage the evidence under the key the drivers read
    // (operations[].flange_failure_evidence). Staging the bare block flat made
    // the 2026-10-31 rerun report native_failure_evidence=null even though the
    // native log carried FLANGE_FAILURE_EVIDENCE.
    stage_operation_result({{"flange_failure_evidence", evidence}});
}

// DEV-052 N05 (2026-10-30): third-wall failure forensics. The 2026-10-30 live
// contrast proved the trigger - an attachment-edge end adjacent to an existing
// bend fails even alone - but not the mechanism: whether the section lands out of
// the bendable area or the wall material overlaps a neighbour is not decidable
// from a bare -1 or a status=6 result. These helpers record, on the failing path
// only and with every query failure left null, the measured facts N06 needs:
//   - the attachment edge's length and both end points (normalized params 0/1);
//   - the two faces sharing that edge with Creo's sheetmetal typing, and the
//     two contour-neighbour edges;
//   - the created feature's status and geometry item count right after the
//     regenerate (round six: PRO_FEAT_UNREGENERATED = 6, no geometry items);
//   - the sketch-frame section leg this implementation wrote (request echo; the
//     measured wall placement comes from the driver's inspection, not here).
// Nothing here changes create/regenerate behaviour, the health check verdict or
// the rollback; a forensics failure is logged and never replaces the original
// error.
static J flange_point_json(const ProVector &point, ProError code) {
    if (code)
        return J();
    return {{"x_mm", point[0]}, {"y_mm", point[1]}, {"z_mm", point[2]}};
}

// Reads a face's surface type and id for the adjacency diagnostics. Returns
// the ProSurfacedata type (PRO_SRF_* from ProSurfacedata.h) or -1 when the
// data cannot be read; *face_id is -1 when the id cannot be read.
static int flange_face_type_id(ProSurface face, int *face_id) {
    *face_id = -1;
    ProSurfaceIdGet(face, face_id);
    ProGeomitemdata *sdata = nullptr;
    if (ProSurfaceDataGet(face, &sdata) != PRO_TK_NO_ERROR || !sdata)
        return -1;
    ProSurfacedata *surf = PRO_SURF_DATA(sdata);
    int type = surf ? (int)surf->type : -1;
    ProGeomitemdataFree(&sdata);
    return type;
}

static J flange_edge_forensics(const J &op) {
    J evidence = J::object();
    ProSelection sel = resolve_flange_edge(op["edge"]);
    ProModelitem item;
    CK(ProSelectionModelitemGet(sel, &item));
    ProSelectionFree(&sel);
    ProEdge edge;
    CK(ProEdgeInit((ProSolid)board, item.id, &edge));
    evidence["id"] = item.id;
    double length = 0;
    ProError length_code = ProEdgeLengthEval(edge, &length);
    log("FLANGE_EDGE_FORENSICS id=%d length_code=%d\n", item.id, length_code);
    evidence["length_mm"] = length_code ? J() : J(length);
    ProVector start = {0, 0, 0}, start_d1, start_d2, start_dir;
    ProVector end = {0, 0, 0}, end_d1, end_d2, end_dir;
    ProError start_code = ProEdgeXyzdataEval(edge, 0.0, start, start_d1, start_d2, start_dir);
    ProError end_code = ProEdgeXyzdataEval(edge, 1.0, end, end_d1, end_d2, end_dir);
    log("FLANGE_EDGE_FORENSICS end_code=%d,%d\n", start_code, end_code);
    evidence["end0_mm"] = flange_point_json(start, start_code);
    evidence["end1_mm"] = flange_point_json(end, end_code);
    ProEdge neighbour1 = nullptr, neighbour2 = nullptr;
    ProSurface face1 = nullptr, face2 = nullptr;
    ProError neighbours_code = ProEdgeNeighborsGet(edge, &neighbour1, &neighbour2, &face1, &face2);
    evidence["neighbors_code"] = neighbours_code;
    if (neighbours_code) {
        log("FLANGE_EDGE_FORENSICS neighbors_code=%d\n", neighbours_code);
        evidence["adjacent_faces"] = J();
        evidence["adjacent_edges"] = J();
        return evidence;
    }
    J faces = J::array();
    for (ProSurface face : {face1, face2}) {
        int id = -1;
        ProSmtSurfType type = PRO_SMT_SURF_NON_SMT;
        ProError id_code = ProSurfaceIdGet(face, &id);
        ProError type_code = ProSmtSurfaceTypeGet((ProPart)board, face, &type);
        faces.push_back({{"id", id_code ? J() : J(id)},
                         {"smt_type", type_code ? J() : J((int)type)},
                         {"type_code", type_code}});
    }
    J edges = J::array();
    for (ProEdge neighbour : {neighbour1, neighbour2}) {
        int id = -1;
        ProError id_code = ProEdgeIdGet(neighbour, &id);
        edges.push_back({{"id", id_code ? J() : J(id)}, {"id_code", id_code}});
    }
    evidence["adjacent_faces"] = faces;
    evidence["adjacent_edges"] = edges;
    return evidence;
}

static void flange_created_feature_evidence(const J &op, const ProFeature &created) {
    ProFeature feature = created;
    ProFeatStatus status = PRO_FEAT_INACTIVE;
    ProError status_code = ProFeatureStatusGet(&feature, &status);
    if (status_code)
        log("FLANGE_CREATED_STATUS_QUERY code=%d\n", status_code);
    if (status_code || status == PRO_FEAT_ACTIVE)
        return; // healthy or unqueryable: the shared health check stays the judge
    J evidence = J::object();
    evidence["stage"] = "after_regenerate";
    evidence["feature_status"] = (int)status;
    evidence["feature_status_name"] = status == PRO_FEAT_UNREGENERATED ? "unregenerated" : "other";
    evidence["feature_id"] = feature.id;
    J geometry = J::array();
    ProError geometry_code =
        ProFeatureGeomitemVisit(&feature, PRO_TYPE_UNUSED, collect_geom_ids, nullptr, &geometry);
    evidence["geometry_visit_code"] = geometry_code;
    evidence["geometry_item_count"] = geometry.size();
    log("FLANGE_CREATED_UNHEALTHY id=%d status=%d geometry=%d geom_code=%d\n", feature.id,
        (int)status, (int)geometry.size(), geometry_code);
    try {
        evidence["edge_forensics"] = flange_edge_forensics(op);
        if (op.value("op", "") == "sheetmetal_flange_profile") {
            evidence["section_request"] = {
                {"profile", op.at("profile")},
                {"request_derived_guard_extent_mm", op.at("profile_guard_extent_mm")},
                {"note", "request bound only; no observed wall height"}};
        } else {
            double a = op["angle"].get<double>() * acos(-1.0) / 180;
            double h = op["height"].get<double>();
            evidence["section_leg_sketch"] = {
                {"leg_dx", h * sin(a)},
                {"leg_dy", h * cos(a)},
                {"angle_deg", op["angle"]},
                {"height_mm", h},
                {"note", "request echo of the sketch-frame leg; measured wall placement comes "
                         "from the driver's inspection, not from here"}};
        }
    } catch (...) {
        log("FLANGE_EDGE_FORENSICS_FAILED=exception\n");
        evidence["edge_forensics"] = J();
    }
    log("FLANGE_FAILURE_EVIDENCE=%s\n", evidence.dump().c_str());
    // DEV-052 N06: nested under the key the drivers read; see the note in
    // flange_tree_evidence about the flat-staging propagation gap.
    stage_operation_result({{"flange_failure_evidence", evidence}});
}

// DEV-052 N06 (FEAT-014): the 2026-10-31 N05 rerun proved, on real plate-top
// edges, that a flange whose attachment-edge end abuts an existing bend fails
// inside regeneration (feature_status=6, geometry_item_count=0) while the free
// edge builds, and the failure evidence cannot separate section overrun from
// neighbouring-material overlap - the SDK offers no proven corner relief/miter
// API for this create path. This pre-check therefore repairs nothing. Before
// any element tree exists it looks for the confirmed trigger shape at each end
// of the attachment edge and requires BOTH positive signals:
//   1. adjacency - an edge meeting the attachment edge at that end (vertex
//      fan, ProEdgeVertexdataGet) is an arc that borders a cylindrical face
//      (the bend region's boundary);
//   2. consumption - the arc radius stays within the bend-setback bound
//      radius <= 2*(radius + thickness) + tolerance, so the end was consumed by
//      a bend and not by unrelated curvature. The confirmed 2026-10-31 walls
//      consumed exactly radius+thickness = 3.54 mm of flat per end against the
//      2*(2.54+1) = 7.08 mm bound; for bends up to 90 degrees the flat setback
//      never exceeds the outside arc radius, so the radius bound implements the
//      prescribed "edge shortening <= 2*(R+t) + tolerance" conservatively.
// One end suffices: the live contrast showed a single adjacent end already
// fails the wall. Every query failure, a missing part thickness (read through
// part_thickness_read, which BUG-032 notes can be the part-level default rather
// than the wall thickness - the bound is deliberately generous) or a straight
// neighbour leaves the check silent and returns an empty object, so free-edge
// walls (the T03 first-wall contract included) keep the old behaviour exactly.
// The rejection itself happens in generic_sheetmetal_flange, which stages this
// evidence under flange_failure_evidence and fails the job with
// failure_reason=adjacent_bend_ends before any feature is created.
static const double FLANGE_ADJACENT_BEND_TOLERANCE_MM = 1e-3;

static J flange_adjacent_bend_end_evidence(const J &op, int edge_id) {
    J evidence = J::object();
    try {
        double radius = op["radius"].get<double>();
        double thickness = 0;
        bool thickness_known = part_thickness_read(&thickness);
        if (!thickness_known) {
            log("FLANGE_ADJACENT_BEND skip=thickness_unknown\n");
            return J::object();
        }
        double bound = 2 * (radius + thickness) + FLANGE_ADJACENT_BEND_TOLERANCE_MM;
        ProEdge edge;
        CK(ProEdgeInit((ProSolid)board, edge_id, &edge));
        double length = 0;
        ProError length_code = ProEdgeLengthEval(edge, &length);
        ProVector end0, d0a, d0b, d0c, end1, d1a, d1b, d1c;
        ProError end0_code = ProEdgeXyzdataEval(edge, 0.0, end0, d0a, d0b, d0c);
        ProError end1_code = ProEdgeXyzdataEval(edge, 1.0, end1, d1a, d1b, d1c);
        J ends = J::array({{{"end", 0},
                            {"point_mm", flange_point_json(end0, end0_code)},
                            {"adjacent_bend_end", false}},
                           {{"end", 1},
                            {"point_mm", flange_point_json(end1, end1_code)},
                            {"adjacent_bend_end", false}}});
        bool any_hit = false;
        // ProEdge.h semantics, verified against the SDK header (2026-10-31):
        // ProEdgeNeighborsGet's p_edge1/p_edge2 are "the next edge in the
        // contour on p_face1/p_face2" - the contour walk direction is a face
        // storage detail, so BOTH returned edges can sit at the SAME end of
        // the input edge. The 2026-10-31 live rerun hit exactly that on
        // plate-top edge 197: neighbours 207/104 both resolved to the free
        // corner, the bend-side arc was never examined, and unmatched=0 only
        // meant "matched some end". ProEdgeVertexdataGet is the documented
        // per-end primitive - for PRO_EDGE_START / PRO_EDGE_END it returns
        // every edge meeting at that end (p_vertex_arr) plus the surfaces
        // adjacent to those edges (p_surf_arr) - which is the enumeration the
        // adjacency criterion always meant.
        for (ProType end_query : {PRO_EDGE_START, PRO_EDGE_END}) {
            int which = end_query == PRO_EDGE_START ? 0 : 1;
            ProEdgelist end_edges = nullptr;
            ProType *end_types = nullptr;
            ProSurflist end_surfs = nullptr;
            int end_count = 0;
            ProError vertex_code = ProEdgeVertexdataGet(edge, end_query, &end_edges, &end_types,
                                                        &end_surfs, &end_count);
            if (vertex_code) {
                log("FLANGE_ADJACENT_BEND end=%d vertex_code=%d\n", which, vertex_code);
                continue;
            }
            std::string end_faces;
            for (int i = 0; i < end_count && i < 16; ++i) {
                int face_id = -1;
                int face_type = flange_face_type_id(end_surfs[i], &face_id);
                end_faces += (end_faces.empty() ? "" : ";");
                end_faces += std::to_string(face_id) + ":" + std::to_string(face_type);
            }
            log("FLANGE_ADJACENT_BEND_END end=%d edges=%d faces=%s\n", which, end_count,
                end_faces.c_str());
            bool end_hit = ends[which].value("adjacent_bend_end", false);
            for (int i = 0; i < end_count && i < 16; ++i) {
                ProEdge nb = end_edges[i];
                int nb_id = -1;
                ProEdgeIdGet(nb, &nb_id);
                if (nb_id == edge_id)
                    continue; // the attachment edge meets at its own end
                ProGeomitemdata *data = nullptr;
                ProError data_code = ProEdgeDataGet(nb, &data);
                ProCurvedata *curve = data ? PRO_CURVE_DATA(data) : nullptr;
                // ProCurvedata is a union (ProCurvedata.h) - it has no top-level
                // "type" member; the SDK accessor ProCurvedataTypeGet reads the
                // type shared by every union arm (ProObjects.h: PRO_ENT_ARC = 3).
                ProEnttype curve_ent = PRO_ENT_NONE;
                int curve_type =
                    (curve && ProCurvedataTypeGet(curve, &curve_ent) == PRO_TK_NO_ERROR)
                        ? (int)curve_ent
                        : -1;
                double arc_radius = 0;
                ProVector arc_v1, arc_v2, arc_origin;
                double arc_start = 0, arc_end = 0;
                bool is_arc = !data_code && curve && curve_type == PRO_ENT_ARC &&
                              ProArcdataGet(curve, arc_v1, arc_v2, arc_origin, &arc_start, &arc_end,
                                            &arc_radius) == PRO_TK_NO_ERROR;
                // The neighbour edge's own two faces: ProEdge.h documents
                // ProEdgeNeighborsGet's p_face1/p_face2 as the input edge's
                // adjacent surfaces ("The first/second adjacent surface"), so
                // calling it on the neighbour returns exactly the faces that
                // neighbour borders - the cylinder check keeps its pairing to
                // the arc instead of scanning the whole vertex fan.
                J bend_faces = J::array();
                std::string nb_faces;
                {
                    ProEdge fa1 = nullptr, fa2 = nullptr;
                    ProSurface sfa = nullptr, sfb = nullptr;
                    ProError nb_faces_code = ProEdgeNeighborsGet(nb, &fa1, &fa2, &sfa, &sfb);
                    if (nb_faces_code) {
                        nb_faces = "code=" + std::to_string((int)nb_faces_code);
                    } else {
                        for (ProSurface face : {sfa, sfb}) {
                            if (!face)
                                continue;
                            int face_id = -1;
                            int face_type = flange_face_type_id(face, &face_id);
                            nb_faces += (nb_faces.empty() ? "" : ";");
                            nb_faces += std::to_string(face_id) + ":" + std::to_string(face_type);
                            if (face_type == PRO_SRF_CYL)
                                bend_faces.push_back(face_id);
                        }
                    }
                }
                if (data)
                    ProGeomitemdataFree(&data);
                bool adjacent = is_arc && !bend_faces.empty() && arc_radius <= bound;
                log("FLANGE_ADJACENT_BEND_NB end=%d id=%d curve_type=%d is_arc=%d "
                    "radius=%.4f faces=%s\n",
                    which, nb_id, curve_type, is_arc ? 1 : 0, is_arc ? arc_radius : 0.0,
                    nb_faces.c_str());
                // Keep the first adjacency hit's evidence for this end: a
                // later non-adjacent neighbour (e.g. the straight edge after
                // the bend arc in the vertex fan) must not overwrite the arc's
                // radius with null - the summary reads it as a number.
                if (!end_hit || adjacent) {
                    J row = {{"neighbor_edge_id", nb_id},
                             {"neighbor_edge_type", curve_type},
                             {"neighbor_arc", is_arc},
                             {"neighbor_radius_mm", is_arc ? J(arc_radius) : J()},
                             {"radius_bound_mm", bound},
                             {"bend_face_ids", bend_faces},
                             {"adjacent_bend_end", adjacent}};
                    row["point_mm"] = ends[which].at("point_mm");
                    ends[which].update(row);
                }
                if (adjacent) {
                    end_hit = true;
                    any_hit = true;
                }
                ends[which]["adjacent_bend_end"] = end_hit;
            }
            ProArrayFree((ProArray *)&end_edges);
            ProArrayFree((ProArray *)&end_types);
            ProArrayFree((ProArray *)&end_surfs);
        }
        log("FLANGE_ADJACENT_BEND edge=%d end0=%d end1=%d\n", edge_id,
            ends[0].value("adjacent_bend_end", false) ? 1 : 0,
            ends[1].value("adjacent_bend_end", false) ? 1 : 0);
        if (!any_hit)
            return J::object();
        evidence["stage"] = "before_create";
        evidence["edge_id"] = edge_id;
        evidence["edge_length_mm"] = length_code ? J() : J(length);
        evidence["radius_mm"] = radius;
        evidence["part_thickness_mm"] = thickness;
        evidence["radius_bound_mm"] = bound;
        evidence["tolerance_mm"] = FLANGE_ADJACENT_BEND_TOLERANCE_MM;
        evidence["ends"] = ends;
        return evidence;
    } catch (ProError code) {
        log("FLANGE_ADJACENT_BEND_FAILED=%d\n", code);
        return J::object();
    } catch (...) {
        log("FLANGE_ADJACENT_BEND_FAILED=exception\n");
        return J::object();
    }
}

static std::string flange_adjacent_ends_summary(const J &evidence) {
    std::string summary;
    // Copy, not pointer: value() returns a temporary that would dangle in a
    // pointer initializer_list before the loop body runs.
    const J rows = evidence.value("ends", J::array());
    for (const auto &row : rows) {
        if (!row.value("adjacent_bend_end", false))
            continue;
        summary += (summary.empty() ? "" : "; ");
        summary += "end";
        summary += row.contains("end") && row["end"].is_number()
                       ? std::to_string(row["end"].get<int>())
                       : std::string("?");
        summary += ": neighbour arc edge ";
        summary += row.contains("neighbor_edge_id") && row["neighbor_edge_id"].is_number()
                       ? std::to_string(row["neighbor_edge_id"].get<int>())
                       : std::string("?");
        summary += " radius ";
        summary += row.contains("neighbor_radius_mm") && row["neighbor_radius_mm"].is_number()
                       ? std::to_string(row["neighbor_radius_mm"].get<double>())
                       : std::string("?");
        summary += " mm within the bend-setback bound ";
        summary += row.contains("radius_bound_mm") && row["radius_bound_mm"].is_number()
                       ? std::to_string(row["radius_bound_mm"].get<double>())
                       : std::string("?");
        summary += " mm, bend faces ";
        summary += row["bend_face_ids"].dump();
    }
    return summary;
}

// R09 (FEAT-014, 0.13.0 feedback §3.3): the pre-create error must not hand a
// native_planar model the conversion-only wall_contract recipe. The first-wall
// source is recorded in the model's aliases: wall_contract only for the
// thin-extrusion conversion (creo_sheetmetal_wall), planar_wall only for
// creo_sheetmetal_planar_wall. When neither is present the source is unknown,
// so no first-wall recipe is offered instead of defaulting to the old one.
static std::string flange_first_wall_guide() {
    bool planar = false, conversion = false;
    for (auto item = aliases.begin(); item != aliases.end(); ++item) {
        const J &record = item.value();
        if (!record.is_object())
            continue;
        if (record.contains("planar_wall") && record["planar_wall"].is_object())
            planar = true;
        if (record.contains("wall_contract") && record["wall_contract"].is_object())
            conversion = true;
    }
    if (planar && !conversion)
        return "This model's first wall was created by creo_sheetmetal_planar_wall "
               "(template='native_planar'); that wall's result carries the measured frame "
               "(origin/u_axis/v_axis/normal) and envelope. Pick an edge on a green/white wall "
               "face boundary of that wall; this model has no wall_contract.";
    if (conversion && !planar)
        return "Frame contract: depth grows one-sided along the signed sketch normal and "
               "thickness is the sheet gauge spread centered on the sketch line, so the "
               "green/white wall faces are the gauge faces (see wall_contract.wall_face_ids). "
               "To build a horizontal base plate whose large faces are the wall faces, sketch "
               "on the YZ plane (or a YZ plane with offset) one line along +Y and call "
               "sheetmetal_wall with depth=plate size along the normal and thickness=sheet "
               "thickness; the frozen recipe with coordinates is "
               "examples/sheetmetal_base_yz.json. Confirm the result via wall_contract.frame "
               "and wall_face_ids before attaching flanges.";
    return "This model does not report which first wall created it, so no first-wall recipe is "
           "given here. Re-read the wall faces with creo_inspect_model and pick an edge on a "
           "green/white wall face boundary.";
}

static std::string flange_edge_reference_contract() {
    const int index = generated_identity_index();
    return "operations[i].edge must be {kind:'edge',id:N} whose id is the current edge id read "
           "from creo_inspect_model, or {kind:'edge_geometry',endpoints_mm:[[x,y,z],[x,y,z]],"
           "tolerance_mm:1e-6} whose two straight-edge endpoints match exactly one current model "
           "edge; here i=" +
           std::to_string(index) + " (operations[" + std::to_string(index) + "].edge)";
}

// R10: edge ids change whenever the model rebuilds, so a plan that must keep
// targeting one physical edge can name its two straight-edge endpoints in
// millimetres instead. The match is undirected, must be unique and is re-queried
// on every operation; non-straight edges and an unknown model length unit are
// refused rather than guessed. {kind:'edge',id:N} keeps working unchanged.
struct FlangeEdgeScan {
    V points[2];
    double tolerance = 1e-6;
    double scale = 1;
    std::set<int> seen;
    std::set<int> matches;
    std::vector<geometry_diagnostics::Candidate> candidates;
    int straight = 0;
};
static bool flange_point_within(const V &actual, const V &expected, double tolerance) {
    return fabs(actual[0] - expected[0]) <= tolerance &&
           fabs(actual[1] - expected[1]) <= tolerance && fabs(actual[2] - expected[2]) <= tolerance;
}
static ProError flange_match_edge(ProEdge edge, ProError status, ProAppData data) {
    auto *scan = (FlangeEdgeScan *)data;
    int id = -1;
    if (status || ProEdgeIdGet(edge, &id))
        return PRO_TK_NO_ERROR;
    ProGeomitemdata *geometry = nullptr;
    if (ProEdgeDataGet(edge, &geometry) || !geometry)
        return PRO_TK_NO_ERROR;
    Pro3dPnt start = {}, end = {};
    auto curve = geometry->data.p_curve_data;
    bool straight = curve && !ProLinedataGet(curve, start, end);
    ProGeomitemdataFree(&geometry);
    if (!straight || !scan->seen.insert(id).second)
        return PRO_TK_NO_ERROR;
    scan->straight++;
    V first = {start[0] * scan->scale, start[1] * scan->scale, start[2] * scan->scale};
    V second = {end[0] * scan->scale, end[1] * scan->scale, end[2] * scan->scale};
    scan->candidates.push_back(geometry_diagnostics::candidate(id, first, second, scan->points));
    if ((flange_point_within(first, scan->points[0], scan->tolerance) &&
         flange_point_within(second, scan->points[1], scan->tolerance)) ||
        (flange_point_within(second, scan->points[0], scan->tolerance) &&
         flange_point_within(first, scan->points[1], scan->tolerance)))
        scan->matches.insert(id);
    return PRO_TK_NO_ERROR;
}
struct FlangeSurfaceScan {
    ProSurface surface;
    FlangeEdgeScan *scan;
};
static ProError flange_match_contour(ProContour contour, ProError status, ProAppData data) {
    if (status)
        return PRO_TK_NO_ERROR;
    auto *context = (FlangeSurfaceScan *)data;
    return ProContourEdgeVisit(context->surface, contour, flange_match_edge, nullptr,
                               context->scan);
}
static ProError flange_match_surface(ProSurface surface, ProError status, ProAppData data) {
    if (status)
        return PRO_TK_NO_ERROR;
    FlangeSurfaceScan context{surface, (FlangeEdgeScan *)data};
    return ProSurfaceContourVisit(surface, flange_match_contour, nullptr, &context);
}
static int flange_geometry_edge_id(const J &edge_ref) {
    FlangeEdgeScan scan;
    scan.tolerance = edge_ref.value("tolerance_mm", 1e-6);
    for (int end = 0; end < 2; end++) {
        auto point = edge_ref.at("endpoints_mm").at(end);
        scan.points[end] = {point.at(0).get<double>(), point.at(1).get<double>(),
                            point.at(2).get<double>()};
    }
    InspectionLengthUnits units = inspect_length_units((ProMdl)board);
    MillimeterScale scale = length_scale_to_mm((ProMdl)board, units);
    if (!scale.known)
        throw std::runtime_error(
            "sheetmetal_flange edge_geometry cannot convert the model length unit to "
            "millimetres; pass {kind:'edge',id:N} from creo_inspect_model instead");
    scan.scale = scale.scale;
    ProSolidBody *bodies = nullptr;
    int count = 0;
    CK(ProSolidBodiesCollect((ProSolid)board, &bodies));
    CK(ProArraySizeGet((ProArray)bodies, &count));
    for (int index = 0; index < count; index++) {
        ProSolidBodyState state;
        CK(ProSolidBodyStateGet(&bodies[index], &state));
        if (state != PRO_BODY_STATE_ACTIVE)
            continue;
        CK(ProSolidBodySurfaceVisit(&bodies[index], flange_match_surface, (ProAppData)&scan));
    }
    auto point_text = [&scan](int end) {
        return "[" + std::to_string(scan.points[end][0]) + ", " +
               std::to_string(scan.points[end][1]) + ", " + std::to_string(scan.points[end][2]) +
               "]";
    };
    log("FLANGE_EDGE_GEOMETRY straight=%d matches=%d tolerance=%.9f\n", scan.straight,
        (int)scan.matches.size(), scan.tolerance);
    if (scan.matches.size() == 1)
        return *scan.matches.begin();
    if (scan.matches.empty()) {
        std::string nearest;
        J nearest_edges = J::array();
        auto mm = [](double value) {
            std::ostringstream stream;
            stream << std::setprecision(12) << value;
            return stream.str();
        };
        for (const auto &item : geometry_diagnostics::nearest_candidates(scan.candidates)) {
            nearest_edges.push_back(
                {{"id", item.id},
                 {"endpoints_mm", J::array({J::array({item.endpoints[0][0], item.endpoints[0][1],
                                                      item.endpoints[0][2]}),
                                            J::array({item.endpoints[1][0], item.endpoints[1][1],
                                                      item.endpoints[1][2]})})},
                 {"endpoint_errors_mm",
                  J::array({item.endpoint_errors_mm[0], item.endpoint_errors_mm[1]})}});
            auto point = [&mm](const geometry_diagnostics::Point &value) {
                return "[" + mm(value[0]) + ", " + mm(value[1]) + ", " + mm(value[2]) + "]";
            };
            nearest += (nearest.empty() ? "" : "; ") + std::string("id=") +
                       std::to_string(item.id) + " endpoints_mm=" + point(item.endpoints[0]) + "," +
                       point(item.endpoints[1]) + " endpoint_errors_mm=[" +
                       mm(item.endpoint_errors_mm[0]) + ", " + mm(item.endpoint_errors_mm[1]) + "]";
        }
        stage_operation_result({{"edge_geometry_diagnostic",
                                 {{"nearest_edges", nearest_edges},
                                  {"tolerance_mm", scan.tolerance},
                                  {"candidate_limit", 5},
                                  {"straight_edge_count", scan.straight}}}});
        throw std::runtime_error(
            "sheetmetal_flange edge_geometry endpoints " + point_text(0) + " and " + point_text(1) +
            " matched none of the " + std::to_string(scan.straight) +
            " straight model edges (tolerance_mm=" + std::to_string(scan.tolerance) +
            "); nearest straight edges (diagnostic only; endpoint errors use the best "
            "undirected one-to-one request pairing): " +
            (nearest.empty() ? "none" : nearest) +
            "; edge ids and geometry change when the model rebuilds, so re-read "
            "creo_inspect_model edges[].start/end and pass current coordinates");
    }
    std::string ids;
    for (int id : scan.matches)
        ids += (ids.empty() ? "" : ", ") + std::to_string(id);
    throw std::runtime_error(
        "sheetmetal_flange edge_geometry endpoints " + point_text(0) + " and " + point_text(1) +
        " matched " + std::to_string(scan.matches.size()) + " edges (ids " + ids +
        "); use a smaller tolerance_mm or endpoints that belong to exactly one edge");
}
static ProSelection resolve_flange_edge(const J &edge_ref) {
    std::string kind = edge_ref.value("kind", "");
    if (kind == "edge")
        return resolve(edge_ref);
    if (kind == "geometry_selector") {
        if (edge_ref.value("target", "") != "edge")
            throw std::runtime_error(
                "sheetmetal_flange geometry_selector must target an edge, not a surface");
        return resolve(edge_ref);
    }
    return selection(flange_geometry_edge_id(edge_ref), PRO_EDGE);
}

static void generic_sheetmetal_flange(const J &input_op) {
    J op = input_op;
    // MCP-P10-01 direct fix (2026-12-05): a flange whose attachment edge ends
    // inside the sheet used to trim the adjacent same-side material (live P10:
    // the Y envelope shrank by 6.35 mm). The native bend-end rip relief keeps
    // that strip (probe: adjacent_material=status none, envelope 44.65x41x30).
    // The rip is not free on every shape: a P08 lip whose edge ends in corner
    // rounds changed volume/surface by ~0.02 % with an eager rip. The fix is
    // therefore lazy: build the pre-fix no-relief tree first, keep it when the
    // receipt finds no adjacent loss, and only when loss is detected delete that
    // feature and rebuild once with rip/both. Explicit relief and
    // auto_relief=false bypass the probe entirely.
    const bool auto_relief_requested =
        (!op.contains("relief") || op.at("relief").is_null()) && op.value("auto_relief", true);
    bool auto_relief_applied = op.value("_auto_relief_retry", false);
    if (auto_relief_applied)
        log("FLANGE_AUTO_RELIEF_RETRY type=rip ends=both\n");
    bool profile_candidate = op.value("op", "") == "sheetmetal_flange_profile";
    J candidate_section;
    if (profile_candidate) {
        if (op.contains("height") || op.contains("angle"))
            throw std::runtime_error("profile flange forbids height/angle");
        // This candidate is only admitted on actual millimeter models. A failed
        // SDK units query propagates; unknown/non-mm never receives mm coordinates.
        ProUnitsystem units;
        ProUnititem length_unit;
        CK(ProMdlPrincipalunitsystemGet(board, &units));
        CK(ProUnitsystemUnitGet(&units, PRO_UNITTYPE_LENGTH, &length_unit));
        if (wcscmp(length_unit.name, L"mm"))
            throw std::runtime_error("profile flange requires actual mm model units");
        double extent;
        candidate_section = flange_profile_request(op.at("profile"), extent);
        op["profile_guard_extent_mm"] = extent;
    } else if (op.contains("profile")) {
        throw std::runtime_error("legacy flange forbids raw profile payload");
    }
    // Validate the relief request before any feature exists so an unsupported
    // combination cannot leave a created-but-wrong wall behind.
    FlangeReliefRequest relief_request = flange_relief_request(op);
    // FEAT-014: the miter request is the only documented release for the
    // adjacent-bend-ends guard below; it is validated here for the same reason.
    FlangeMiterRequest miter_request = flange_miter_request(op);
    J adjacent_allowed;
    int edge_id = -1;
    // R09/R10: name the plan position and the accepted reference shapes before
    // the generic resolver can answer with a bare {kind:...} message.
    {
        J edge_ref = op.value("edge", J());
        bool valid =
            edge_ref.is_object() && edge_ref.contains("kind") && edge_ref["kind"].is_string();
        if (valid && edge_ref["kind"] == "edge")
            valid = edge_ref.contains("id") && edge_ref["id"].is_number_integer() &&
                    edge_ref["id"].get<long long>() >= 0 &&
                    edge_ref["id"].get<long long>() <= 2147483647LL;
        else if (valid && edge_ref["kind"] == "edge_geometry") {
            J endpoints = edge_ref.contains("endpoints_mm") ? edge_ref["endpoints_mm"] : J::array();
            valid = endpoints.is_array() && endpoints.size() == 2;
            for (auto point : endpoints) {
                valid = valid && point.is_array() && point.size() == 3;
                for (auto coordinate : point)
                    valid =
                        valid && coordinate.is_number() && std::isfinite(coordinate.get<double>());
            }
            double tolerance = edge_ref.value("tolerance_mm", 1e-6);
            valid = valid && std::isfinite(tolerance) && tolerance >= 1e-9 && tolerance <= 1000;
        } else
            valid = false;
        if (!valid)
            throw std::runtime_error("sheetmetal_flange " + flange_edge_reference_contract() +
                                     "; got " + edge_ref.dump());
    }
    // DEV-051 T05/T11: a flange can only attach to an edge that borders a sheetmetal
    // wall face. Creo's own query answers PRO_TK_BAD_CONTEXT (-8) for an edge of a side
    // (rim) surface, and ProFeatureWithoptionsCreate then fails with a bare -1 and an
    // empty element error list. Reject that input here, carrying the raw code, so the
    // caller is not sent back to guessing.
    {
        ProSelection probe = resolve_flange_edge(op["edge"]);
        ProModelitem item;
        CK(ProSelectionModelitemGet(probe, &item));
        ProSelectionFree(&probe);
        edge_id = item.id;
        ProEdge handle;
        CK(ProEdgeInit((ProSolid)board, item.id, &handle));
        ProEdge *contour = nullptr;
        ProError code = ProSmtedgeContourGet((ProPart)board, handle, &contour);
        int count = 0;
        if (!code) {
            CK(ProArraySizeGet((ProArray)contour, &count));
            ProArrayFree((ProArray *)&contour);
        }
        log("FLANGE_ATTACH_EDGE id=%d smt_contour_code=%d smt_contour=%d\n", item.id, code, count);
        if (code == PRO_TK_BAD_CONTEXT)
            throw std::runtime_error(
                "sheetmetal_flange cannot attach to edge " + std::to_string(item.id) + " (" +
                flange_edge_reference_contract() +
                "): ProSmtedgeContourGet returned PRO_TK_BAD_CONTEXT (-8), so this edge is not "
                "on a sheetmetal wall face (green/white contour). Pick an edge on a wall face "
                "boundary: an edge shared by two side/rim surfaces cannot carry a flange. " +
                flange_first_wall_guide());
    }
    // DEV-052 N06 (FEAT-014): the confirmed trigger shape - an attachment-edge
    // end adjacent to an existing bend - is refused here, before any feature
    // exists, instead of failing inside regeneration and rolling back. See
    // flange_adjacent_bend_end_evidence for the dual-evidence criterion and its
    // default compatibility: a silent check never blocks the stock path.
    // R09 (0.13.0 feedback §3.1): a supplied bend-end relief parameter
    // (relief_request) never bypasses the refusal, because that relief is not
    // proven to remove corner overlap. FEAT-014 (2026-11-06) adds exactly one
    // release: an explicit miter_cuts request, which puts PRO_E_SMT_MTR_CUTS on
    // the same wall feature so Creo cuts the overlap itself. Without that
    // request the guard behaves exactly as before.
    {
        J adjacency = flange_adjacent_bend_end_evidence(op, edge_id);
        if (!adjacency.empty() && !miter_request.requested) {
            adjacency["failure_reason"] = "adjacent_bend_ends";
            std::string summary = flange_adjacent_ends_summary(adjacency);
            stage_operation_result({{"flange_failure_evidence", adjacency}});
            log("FLANGE_ADJACENT_BEND_REJECT edge=%d %s\n", adjacency["edge_id"].get<int>(),
                summary.c_str());
            throw std::runtime_error(
                "sheetmetal_flange rejected before create (failure_reason=adjacent_bend_ends): "
                "attachment edge " +
                std::to_string(adjacency["edge_id"].get<int>()) +
                " has end(s) adjacent to existing bends: " + summary +
                ". The 2026-10-31 live probes proved this shape fails inside regeneration "
                "(feature_status=6, no geometry) and the failure evidence cannot separate "
                "section overrun from neighbouring-material overlap. The current bend-end relief "
                "is not proven to resolve this corner "
                "overlap: it trims a bend end, not "
                "a corner run or miter. To build such a wall, pass miter_cuts {width, offset} "
                "(FEAT-014): that adds the native PRO_E_SMT_MTR_CUTS gap to this flange so Creo "
                "cuts the end overlap; without it the adjacent guard refuses the wall before "
                "submission whatever relief the caller passes. Attach the flange to an edge "
                "whose ends are clear of existing bends, or request miter_cuts.");
        }
        if (!adjacency.empty()) {
            // Allowed only by the explicit miter request; the evidence is kept in
            // the operation extra so the release is visible in the result.
            adjacency["failure_reason"] = "adjacent_bend_ends";
            adjacency["allowed_by_miter_cut"] = true;
            log("FLANGE_ADJACENT_BEND_ALLOWED edge=%d miter=on\n", adjacency["edge_id"].get<int>());
            adjacent_allowed = adjacency;
        }
    }
    ProSection section;
    CK(ProSection2DAlloc(&section));
    ProName section_name;
    wcscpy_s(section_name, wide(op["label"]).c_str());
    CK(ProSectionNameSet(section, section_name));
    // DEV-051 T05/T11 fourth round: build the section like the stock shapes in
    // <creo_root>/Common Files/text/smt/flange_shapes - every one of them holds a single
    // line, one coordinate system and one length dimension, and none holds a centerline.
    // The leg is measured from the plane normal, not from the parent wall plane: Creo
    // sweeps the section along the edge, sketch +x is the direction normal to the parent
    // wall and sketch +y lies inside the parent wall. Angle 90 therefore needs the leg on
    // sketch +x, and angle 0 is a straight in-plane continuation. The drawn sign does not
    // pick the extension direction (Creo normalises it); PRO_E_SMT_FLANGE_SEC_FLIP does.
    J profile;
    if (profile_candidate)
        profile = candidate_section;
    else {
        double a = op["angle"].get<double>() * acos(-1.0) / 180, h = op["height"];
        double leg[2] = {h * sin(a), h * cos(a)};
        profile = {
            {"profile", J::array({{{"type", "line"},
                                   {"name", "wall"},
                                   {"start", J::array({0, 0})},
                                   {"end", J::array({leg[0], leg[1]})}}})},
            {"dimensions", J::array({{{"name", "height"},
                                      {"type", "length"},
                                      {"refs", J::array({{{"entity", "wall"}}})},
                                      {"value", h},
                                      {"position", J::array({leg[0] * 0.5 + 2 * cos(a),
                                                             leg[1] * 0.5 - 2 * sin(a)})}}})},
            {"constraints", J::array()}};
    }
    J extra = populate_profile(section, profile);
    if (profile_candidate)
        extra["request_derived_guard_extent_mm"] = op.at("profile_guard_extent_mm");
    ProElement root = node(nullptr, PRO_E_FEATURE_TREE);
    integer(root, PRO_E_FEATURE_TYPE, PRO_FEAT_WALL);
    integer(root, PRO_E_SMT_WALL_TYPE, PRO_SMT_WALL_TYPE_FLANGE);
    integer(root, PRO_E_SMT_FLANGE_TYPE, PRO_FLANGE_WALL_TYPE_2D_SWEPT);
    text(root, PRO_E_STD_FEATURE_NAME, wide(op["label"]).c_str());
    ProSelection edge = resolve_flange_edge(op["edge"]);
    ProReference edge_ref;
    CK(ProSelectionToReference(edge, &edge_ref));
    ProCollection chain;
    CK(ProCrvcollectionAlloc(&chain));
    ProCrvcollinstr instruction;
    CK(ProCrvcollinstrAlloc(PRO_CURVCOLL_TAN_INSTR, &instruction));
    CK(ProCrvcollinstrReferenceAdd(instruction, edge_ref));
    CK(ProCrvcollectionInstructionAdd(chain, instruction));
    CK(ProElementCollectionSet(node(root, PRO_E_STD_CURVE_COLLECTION_APPL), chain));
    ProCollectionFree(&chain);
    ProSelectionFree(&edge);
    // BUG-047 / DEV-051 A: the edge chain normal is not the direction switch. With
    // flip=false (PRO_FLANGE_TRAJ_NORM_NO_FLIP = 1) and flip=true (-1) the 2026-10-29
    // 22:06 run produced identical bbox, identical volume and the same side, and
    // ProSmtFlangeWall.h lists only PRO_B_TRUE/PRO_B_FALSE for this element, so -1 is not
    // a usable second value. It stays at the stock NO_FLIP like ptu_featcreat's
    // UgSmtFlgWallCreate.c. PRO_E_SMT_FLANGE_SEC_FLIP sets the section extension
    // relative to the attachment face. The separate WALL_THICKNESS_FLIP moves
    // the flange gauge across the free end of the parent wall (BUG-186).
    integer(root, PRO_E_SMT_FLANGE_TRAJ_CRV_NORM, PRO_FLANGE_TRAJ_NORM_NO_FLIP);
    ProElement sec = node(root, PRO_E_STD_SECTION);
    integer(sec, PRO_E_STD_SEC_METHOD, PRO_SEC_SKETCH);
    CK(ProElementSpecialvalueSet(node(sec, PRO_E_SKETCHER), (ProAppData)section));
    integer(root, PRO_E_SMT_WALL_SHARPS_TO_BENDS, PRO_B_TRUE);
    int sec_flip = op.value("flip", false) ? PRO_B_FALSE : PRO_B_TRUE;
    integer(root, PRO_E_SMT_FLANGE_SEC_FLIP, sec_flip);
    log("FLANGE_SIDE sec_flip=%d bend_side=%s\n", sec_flip,
        sec_flip == PRO_B_TRUE ? "outward" : "inward");
    // DEV-051 T05 (2026-10-30): the third-wall trimmed contrast needs a flange that
    // stops short of both chain ends. Without end_trim_mm the tree is byte-for-byte
    // the old one (both sides TO_END, same as the stock UgSmtFlgWallCreate.c). With
    // it, both sides become blind with the requested offset. ProSmtFlangeWall.h only
    // documents DEPTH_OFFSET as "double", so whether Creo measures that offset as a
    // setback from each chain end or a wall length from the section is not decidable
    // offline: the T05 box driver first probes the semantics on a free first wall
    // (measured volume classifies the interpretation) and only then uses the trim on
    // the third wall. This branch exists to make that mandated contrast runnable.
    bool trim_requested = op.contains("end_trim_mm") && !op.at("end_trim_mm").is_null();
    double trim = 0.0;
    if (trim_requested) {
        trim = op.at("end_trim_mm").get<double>();
        if (!(trim > 0.0))
            throw std::runtime_error(
                "sheetmetal_flange end_trim_mm must be a number greater than 0 in model "
                "units; omit it for the full-edge wall");
        log("FLANGE_END_TRIM requested_mm=%.6f\n", trim);
    }
    ProElement depth = node(root, PRO_E_SMT_FLANGE_DEPTH);
    if (trim_requested) {
        integer(node(depth, PRO_E_SMT_FLANGE_SIDE_1_DEPTH), PRO_E_SMT_FLANGE_DEPTH_TYPE,
                PRO_WALL_LEN_TYPE_BLIND);
        real(node(depth, PRO_E_SMT_FLANGE_SIDE_1_DEPTH), PRO_E_SMT_FLANGE_DEPTH_OFFSET, trim);
        integer(node(depth, PRO_E_SMT_FLANGE_SIDE_2_DEPTH), PRO_E_SMT_FLANGE_DEPTH_TYPE,
                PRO_WALL_LEN_TYPE_BLIND);
        real(node(depth, PRO_E_SMT_FLANGE_SIDE_2_DEPTH), PRO_E_SMT_FLANGE_DEPTH_OFFSET, trim);
    } else {
        integer(node(depth, PRO_E_SMT_FLANGE_SIDE_1_DEPTH), PRO_E_SMT_FLANGE_DEPTH_TYPE,
                PRO_WALL_LEN_TYPE_TO_END);
        integer(node(depth, PRO_E_SMT_FLANGE_SIDE_2_DEPTH), PRO_E_SMT_FLANGE_DEPTH_TYPE,
                PRO_WALL_LEN_TYPE_TO_END);
    }
    ProElement fillet = node(root, PRO_E_SMT_FILLETS);
    integer(fillet, PRO_E_SMT_FILLETS_USE_RAD, PRO_B_TRUE);
    integer(fillet, PRO_E_SMT_FILLETS_SIDE, PRO_BEND_RAD_INSIDE);
    real(fillet, PRO_E_SMT_FILLETS_VALUE, op["radius"]);
    const std::string bend_position = op.value("bend_position", "profile_on_edge");
    int height_type_code = PRO_SMT_WALL_HEIGHT_NONE;
    bool uses_bend_pos_offset = false;
    if (bend_position == "profile_on_edge") {
        height_type_code = PRO_SMT_WALL_HEIGHT_NONE;
    } else if (bend_position == "bend_outside") {
        height_type_code = PRO_BEND_POSITION_BEND_OUTSIDE;
    } else if (bend_position == "offset_bend_apex") {
        height_type_code = PRO_BEND_POSITION_OFFSET_BEND_APEX;
        uses_bend_pos_offset = true;
    } else if (bend_position == "offset_bend_start") {
        height_type_code = PRO_BEND_POSITION_OFFSET_BEND_START;
        uses_bend_pos_offset = true;
    } else {
        throw std::runtime_error(
            "sheetmetal_flange bend_position must be profile_on_edge, bend_outside, "
            "offset_bend_apex or offset_bend_start; got " +
            bend_position);
    }
    ProElement wall_height = node(root, PRO_E_SMT_WALL_HEIGHT);
    integer(wall_height, PRO_E_SMT_WALL_HEIGHT_TYPE, height_type_code);
    if (uses_bend_pos_offset) {
        if (!op.contains("bend_position_offset_mm") || op.at("bend_position_offset_mm").is_null())
            throw std::runtime_error("sheetmetal_flange bend_position=" + bend_position +
                                     " requires bend_position_offset_mm");
        real(wall_height, PRO_E_SMT_WALL_HEIGHT_VALUE,
             op.at("bend_position_offset_mm").get<double>());
    }
    log("FLANGE_BEND_POSITION mode=%s code=%d\n", bend_position.c_str(), height_type_code);
    const bool flip_thickness = op.value("flip_thickness", false);
    integer(root, PRO_E_SMT_WALL_THICKNESS_FLIP, flip_thickness ? PRO_B_TRUE : PRO_B_FALSE);
    log("FLANGE_THICKNESS_FLIP requested=%d\n", flip_thickness ? 1 : 0);
    ProElement relief = node(root, PRO_E_SMT_BEND_RELIEF);
    flange_relief_side(relief, PRO_E_SMT_BEND_RELIEF_SIDE1,
                       relief_request.side1 ? relief_request.type_code : PRO_BEND_RLF_NONE,
                       relief_request.width, relief_request.depth);
    flange_relief_side(relief, PRO_E_SMT_BEND_RELIEF_SIDE2,
                       relief_request.side2 ? relief_request.type_code : PRO_BEND_RLF_NONE,
                       relief_request.width, relief_request.depth);
    // FEAT-014: the miter section is written only when requested, so a call
    // without miter_cuts keeps the pre-FEAT-014 element tree byte-for-byte.
    // KEEP_DEF_AREAS is intentionally omitted (SDK: optional).
    if (miter_request.requested) {
        ProElement miter = node(root, PRO_E_SMT_MTR_CUTS);
        integer(miter, PRO_E_SMT_MTR_CUTS_ADD, PRO_B_TRUE);
        ProElement miter_width = node(miter, PRO_E_SMT_MTR_CUTS_WIDTH);
        integer(miter_width, PRO_E_SMT_MTR_CUTS_WIDTH_TYPE, PRO_MITER_CUT_WIDTH_TYPE_BLIND);
        real(miter_width, PRO_E_SMT_MTR_CUTS_WIDTH_VAL, miter_request.width);
        ProElement miter_offset = node(miter, PRO_E_SMT_MTR_CUTS_OFFSET);
        integer(miter_offset, PRO_E_SMT_MTR_CUTS_OFFSET_TYPE, PRO_MITER_CUT_OFFSET_TYPE_BLIND);
        real(miter_offset, PRO_E_SMT_MTR_CUTS_OFFSET_VAL, miter_request.offset);
    }
    ProElement dev = node(root, PRO_E_SMT_DEV_LEN_CALCULATION);
    integer(dev, PRO_E_SMT_DEV_LEN_SOURCE, PRO_DVL_SRC_FEAT_YF_ONLY);
    ProElement y_factor = node(dev, PRO_E_SMT_DEV_LEN_Y_FACTOR);
    integer(y_factor, PRO_E_SMT_DEV_LEN_Y_FACTOR_TYPE, PRO_FACTOR_Y);
    real(y_factor, PRO_E_SMT_DEV_LEN_Y_FACTOR_VALUE, op.value("y_factor", 0.5));
    const J before_envelope = sheetmetal_bend_envelope((ProSolid)board);
    ProFeature f = {};
    try {
        f = create(root);
    } catch (...) {
        // Record both element trees before the failure leaves this scope; the original
        // Toolkit error is rethrown unchanged.
        flange_tree_evidence(root, op);
        throw;
    }
    CK(ProSolidRegenerate((ProSolid)board, PRO_REGEN_NO_FLAGS));
    // DEV-052 N05: round six left the third wall created but PRO_FEAT_UNREGENERATED
    // (status 6, no geometry) and only the shared health check saw it. Snapshot the
    // created feature right here so the failing record carries the forensics while
    // the feature still exists, before the health check fails the job and the
    // rollback removes it. Healthy features return without staging anything.
    flange_created_feature_evidence(op, f);
    CK(ProElementFree(&root));
    // MCP-P10-01: publish (and optionally reject) material removed outside the
    // bend zone. The measurement happens after regeneration, while the created
    // flange is still in the model; an opted-in rejection lets the job rollback
    // restore the verified baseline.
    const J after_envelope = sheetmetal_bend_envelope((ProSolid)board);
    J adjacent_material =
        flange_adjacent_material_block(before_envelope, after_envelope, op["radius"].get<double>());
    extra["adjacent_material"] = adjacent_material;
    // MCP-P10-01 lazy fallback: the no-relief tree is byte-for-byte the old one,
    // so shapes that never lost material (P08 lips) keep their exact geometry.
    // Only a measured loss triggers one delete-and-rebuild with rip/both.
    if (auto_relief_requested && !auto_relief_applied &&
        adjacent_material.value("status", std::string()) == "detected") {
        log("FLANGE_AUTO_RELIEF_TRIGGER feature_id=%d axes=%s\n", f.id,
            adjacent_material["axes"].dump().c_str());
        delete_feature_quiet(f.id);
        J retry = op;
        retry["relief"] = {{"type", "rip"}, {"ends", "both"}};
        retry["_auto_relief_retry"] = true;
        generic_sheetmetal_flange(retry);
        return;
    }
    if (adjacent_material.value("status", std::string()) == "detected" &&
        op.value("reject_adjacent_material_loss", false)) {
        stage_operation_result({{"flange_adjacent_material", adjacent_material}});
        throw std::runtime_error(
            "sheetmetal_flange removed adjacent material outside the bend zone: " +
            adjacent_material["axes"].dump() +
            " (threshold_mm=" + adjacent_material["threshold_mm"].dump() +
            ", sheet_thickness_mm=" + adjacent_material["sheet_thickness_mm"].dump() +
            ", auto_relief=" + std::string(auto_relief_applied ? "true" : "false") +
            "). The bend line spans only part of the sheet and Creo trimmed the material on "
            "the same side of the line; reject_adjacent_material_loss=true rolled the job "
            "back. " +
            std::string(auto_relief_applied
                            ? "The default rip relief was already applied but did not keep this "
                              "shape; split the adjacent material with sheetmetal_split_area "
                              "first, or use a local sheetmetal_bend/sheetmetal_flange on a free "
                              "edge."
                            : "Set auto_relief=true (default) or pass relief={type:'rip',"
                              "ends:'both'} to keep the strip; split the adjacent material with "
                              "sheetmetal_split_area when the relief cannot be used."));
    }
    // DEV-051 T11 2026-10-30: read the relief section back out of the created feature
    // tree. A silent Creo-side reset to the part defaults would otherwise leave a plain
    // wall while the request echo still says rectangular, so divergence fails here
    // instead of passing a relief that is not in the model.
    if (relief_request.side1 || relief_request.side2 || miter_request.requested) {
        ProElement created = nullptr;
        CK(ProFeatureElemtreeExtract(&f, nullptr, PRO_FEAT_EXTRACT_NO_OPTS, &created));
        J side1, side2;
        if (relief_request.side1 || relief_request.side2) {
            ProElement relief_tree = get_path(created, J::array({PRO_E_SMT_BEND_RELIEF}));
            side1 = flange_relief_side_echo(relief_tree, PRO_E_SMT_BEND_RELIEF_SIDE1);
            side2 = flange_relief_side_echo(relief_tree, PRO_E_SMT_BEND_RELIEF_SIDE2);
        }
        J miter_echo;
        if (miter_request.requested) {
            ProElement miter_tree = get_path(created, J::array({PRO_E_SMT_MTR_CUTS}));
            miter_echo = flange_miter_echo(miter_tree);
        }
        CK(ProFeatureElemtreeFree(&f, created));
        if (relief_request.side1 || relief_request.side2) {
            flange_relief_expect("side1", side1, relief_request.side1, relief_request);
            flange_relief_expect("side2", side2, relief_request.side2, relief_request);
            log("SHEETMETAL_FLANGE_RELIEF_ELEMS side1_type=%d side1_width=%.6f "
                "side1_depth_type=%d side1_depth=%.6f side1_length_type=%d side2_type=%d "
                "side2_width=%.6f side2_depth_type=%d side2_depth=%.6f side2_length_type=%d\n",
                side1.at("type").get<int>(), side1.at("width_mm").get<double>(),
                side1.at("depth_type").get<int>(), side1.at("depth_mm").get<double>(),
                side1.at("length_type").get<int>(), side2.at("type").get<int>(),
                side2.at("width_mm").get<double>(), side2.at("depth_type").get<int>(),
                side2.at("depth_mm").get<double>(), side2.at("length_type").get<int>());
            extra["relief_element_echo"] = {{"side1", side1}, {"side2", side2}};
        }
        if (miter_request.requested) {
            flange_miter_expect(miter_echo, miter_request);
            log("SHEETMETAL_FLANGE_MITER_ELEMS add=%d width_type=%d width=%.6f "
                "offset_type=%d offset=%.6f\n",
                miter_echo.at("add").get<int>(), miter_echo.at("width_type").get<int>(),
                miter_echo.at("width_mm").get<double>(), miter_echo.at("offset_type").get<int>(),
                miter_echo.at("offset_mm").get<double>());
            miter_echo["requested"] = true;
            extra["miter_cuts"] = miter_echo;
        }
    }
    extra["section_path"] = J::array({PRO_E_STD_SECTION, PRO_E_SKETCHER});
    if (trim_requested)
        // Request echo next to the measured geometry: the driver's trim-semantics
        // probe classifies the interpretation from the measured volume, not from
        // this echo, so a misread offset shows up as a geometry mismatch.
        extra["depth_trim"] = {{"end_trim_mm", trim},
                               {"side1_depth_type", PRO_WALL_LEN_TYPE_BLIND},
                               {"side2_depth_type", PRO_WALL_LEN_TYPE_BLIND}};
    extra["bend_side"] = sec_flip == PRO_B_TRUE ? "outward" : "inward";
    extra["sec_flip_element"] = sec_flip;
    extra["bend_position"] = bend_position;
    if (uses_bend_pos_offset)
        extra["bend_position_offset_mm"] = op.at("bend_position_offset_mm").get<double>();
    extra["flange_depth_semantics"] = "total_depth_from_outer_face";
    extra["envelope"] = sheetmetal_envelope_delta(before_envelope, after_envelope);
    if (!profile_candidate) {
        J fmath = sheetmetal_bend_math_receipt(
            op["angle"].get<double>(), op["radius"].get<double>(), op.value("y_factor", 0.5));
        extra["bend_allowance"] = fmath;
        if (fmath.contains("bend_allowance_mm")) {
            extra["bend_allowance_mm"] = fmath.at("bend_allowance_mm");
            extra["bend_deduction_mm"] = fmath.at("bend_deduction_mm");
            extra["k_factor"] = fmath.at("k_factor");
        }
    }
    if (flip_thickness)
        extra["flip_thickness"] = true;
    extra["flip_input"] = op.value("flip", false);
    if (op.contains("relief") && !op.at("relief").is_null())
        extra["relief"] = flange_relief_record(op, relief_request);
    if (auto_relief_applied)
        extra["auto_relief"] = {{"type", "rip"}, {"ends", "both"}};
    else if (auto_relief_requested)
        extra["auto_relief"] = {
            {"type", "none"},
            {"reason", "no adjacent material loss detected; the verified no-relief tree was kept"}};
    // FEAT-014: the adjacency evidence that the miter request released. It is an
    // operation extra, never a failure block: the wall was created.
    if (!adjacent_allowed.is_null())
        extra["adjacent_bend_ends_allowed"] = adjacent_allowed;
    remember(op, f, extra);
}
// MCP-P10-02 direct fix: the bend-with-height route lives after the flange
// definition so the production source has exactly one flange declaration
// (source-guard tests slice the real body, not a forward declaration).
static void bend_height_route_to_flange(const J &op, const J &bend_curves, double angle,
                                        double radius) {
    J edge_geometry;
    std::string problem;
    try {
        if (!bend_line_edge_geometry(bend_curves.at(0), op.value("fallback_tolerance_mm", 1e-3),
                                     edge_geometry, problem))
            throw std::runtime_error(problem);
    } catch (const std::exception &error) {
        throw std::runtime_error(
            "sheetmetal_bend height route could not match the bend line to exactly one free "
            "model edge: " +
            std::string(error.what()) +
            ". Use one straight curve/sketch line lying exactly on the edge that should carry "
            "the flange, or call sheetmetal_flange with an explicit edge.");
    }
    J flange_op = {{"op", "sheetmetal_flange"},
                   {"label", op.at("label")},
                   {"edge", edge_geometry},
                   {"height", op.at("height")},
                   {"angle", angle},
                   {"radius", radius},
                   {"flip", op.value("fallback_flip", false)},
                   {"y_factor", op.value("y_factor", 0.5)}};
    if (op.contains("relief") && !op.at("relief").is_null())
        flange_op["relief"] = op.at("relief");
    generic_sheetmetal_flange(flange_op);
    ProFeature folded = feature(op.at("label"));
    log("BEND_HEIGHT_ROUTE label=%s edge=%s height_mm=%.6f angle=%.6f radius=%.6f\n",
        op.at("label").get<std::string>().c_str(), edge_geometry.dump().c_str(),
        op.at("height").get<double>(), angle, radius);
    stage_operation_result(
        {{"op", "sheetmetal_bend"},
         {"feature", op.at("label")},
         {"feature_id", folded.id},
         {"route", "flange_on_free_edge"},
         {"requested_height_mm", op.at("height")},
         {"angle_deg", angle},
         {"radius_mm", radius},
         {"edge", edge_geometry},
         {"bend_line_curves", bend_curves},
         {"note",
          "MCP-P10-02: the bend line lies on a free model edge, so this operation created the "
          "verified flange geometry in one call instead of a Bend that Creo 10 leaves "
          "unregenerated. bend_location/fixed_side/direction do not apply to this route."}});
}

static void fix_component(ProAsmcomp *c) {
    ProAsmcompconstraint *list = nullptr;
    CK(ProArrayAlloc(1, sizeof(ProAsmcompconstraint), 1, (ProArray *)&list));
    CK(ProAsmcompconstraintAlloc(&list[0]));
    CK(ProAsmcompconstraintTypeSet(list[0], PRO_ASM_FIX));
    ProError e = ProAsmcompConstraintsSet(nullptr, c, list);
    ProAsmcompconstraintArrayFree(list);
    check(e, "FixComponent");
}
static J component_aliases_for(int component_id, const J &saved_aliases) {
    J result = J::object();
    for (auto item : saved_aliases)
        if (item.value("feature_id", -1) == component_id)
            result = item.value("component_aliases", J::object());
    if (component_aliases_in_flight.count(component_id))
        result = component_aliases_in_flight.at(component_id);
    return result;
}
static ProSelection component_reference(ProAsmcomp *component, const J &reference) {
    ProMdl child;
    CK(ProAsmcompMdlGet(component, &child));
    ProMdl saved = board;
    J saved_aliases = aliases;
    ProSelection local;
    board = child;
    aliases = component_aliases_for(component->id, saved_aliases);
    // DEV-089 T1: the moving component is being placed by this very job, so it
    // has no solved occurrence pose. An assembly-space selector cannot name it.
    const bool saved_placement = occurrence_placement_available;
    occurrence_placement_available = false;
    try {
        local = resolve(reference);
    } catch (...) {
        occurrence_placement_available = saved_placement;
        board = saved;
        aliases = saved_aliases;
        throw;
    }
    occurrence_placement_available = saved_placement;
    board = saved;
    aliases = saved_aliases;
    ProModelitem mi;
    CK(ProSelectionModelitemGet(local, &mi));
    ProSelectionFree(&local);
    ProIdTable ids = {};
    ids[0] = component->id;
    ProAsmcomppath path;
    CK(ProAsmcomppathInit((ProSolid)board, ids, 1, &path));
    ProSelection contextual;
    CK(ProSelectionAlloc(&path, &mi, &contextual));
    return contextual;
}
// FEAT-068 A1: a geometric selector resolves to a surface id, but a constraint
// is only legal on a real plane (mate/align families) or a real cylinder (insert).
// The Python layer can only filter by shape, so the measured type is re-checked
// here after resolution instead of trusting the selector. BUG-136: the message
// names the constraint type that actually failed; the old text always said
// "concentric/insert" even when the rejected slot was a mate_offset.
static void require_constraint_surface_type(ProSelection selection, const char *role,
                                            bool plane_required, const J &reference,
                                            const std::string &constraint_type) {
    ProModelitem mi;
    CK(ProSelectionModelitemGet(selection, &mi));
    if (mi.type != PRO_SURFACE)
        throw std::runtime_error(std::string(role) +
                                 " selector resolved to a non-surface item; name a surface "
                                 "selector or an explicit {kind:'surface',id:N}");
    ProSurface surface;
    CK(ProSurfaceInit((ProSolid)mi.owner, mi.id, &surface));
    ProGeomitemdata *data = nullptr;
    CK(ProSurfaceDataGet(surface, &data));
    int actual = data && data->data.p_surface_data ? data->data.p_surface_data->type : -1;
    if (data)
        ProGeomitemdataFree(&data);
    const std::string relation = constraint_type.empty() ? "constraint" : constraint_type;
    if (plane_required && actual != PRO_SRF_PLANE)
        throw std::runtime_error(
            std::string(role) + " selector resolved to surface type " + std::to_string(actual) +
            " (" + selector_surface_type_name(actual) + "), but " + relation +
            " needs a real plane (PRO_SRF_PLANE); a cylindrical or free-form surface is not "
            "silently accepted as a plane");
    if (!plane_required && actual != PRO_SRF_CYL) {
        // BUG-132: the old text always said "add radius_mm", even when the
        // caller had already supplied it. The real cause there was a points_mm
        // anchor landing on a cylinder's planar end face. Name the measured type
        // and separate "radius filter" from "surface-type filter".
        const bool has_radius = reference.is_object() && reference.contains("radius_mm");
        std::string text = std::string(role) + " selector resolved to surface type " +
                           std::to_string(actual) + " (" + selector_surface_type_name(actual) +
                           "), but " + relation + " needs a real cylinder (PRO_SRF_CYL). ";
        if (has_radius)
            text +=
                "radius_mm was supplied, so the radius was not the problem: radius_mm filters a "
                "cylinder's radius and is not a surface-type filter. A points_mm anchor that "
                "lies on a cylinder's planar end face resolves to that plane. Move points_mm "
                "onto the cylindrical wall of one piece, pass {kind:'surface',id:N}, or "
                "(insert/concentric only) set coaxial:'any'.";
        else
            text += "add radius_mm+axis so the selector cannot match a plane, or pass an explicit "
                    "cylindrical surface id.";
        throw std::runtime_error(text);
    }
}
// T09: the assembly side of a constraint is either the assembly's own geometry
// (no assembly_component) or a same-level sibling component named explicitly by
// label or feature id. The sibling's model is the resolution context, so a
// reference such as {kind:surface,id:...} means that component's own geometry;
// identity is never inferred from an item_id in another model.
static ProSelection assembly_reference(const J &constraint) {
    const J &reference = constraint.at("assembly_reference");
    const bool sibling =
        constraint.contains("assembly_component") && !constraint.at("assembly_component").is_null();
    ProMdl saved = board;
    J saved_aliases = aliases;
    ProFeature sibling_row = {};
    ProAsmcomp *sibling_component = nullptr;
    if (sibling) {
        sibling_row = feature(constraint.at("assembly_component"));
        ProFeattype type;
        CK(ProFeatureTypeGet(&sibling_row, &type));
        if (type != PRO_FEAT_COMPONENT)
            throw std::runtime_error("assembly_component must name a component of this assembly");
        sibling_component = (ProAsmcomp *)&sibling_row;
        ProMdl child;
        CK(ProAsmcompMdlGet(sibling_component, &child));
        board = child;
        aliases = component_aliases_for(sibling_component->id, saved_aliases);
    }
    ProSelection local;
    bool saved_placement = occurrence_placement_available;
    ProMatrix saved_matrix;
    memcpy(saved_matrix, occurrence_placement, sizeof(ProMatrix));
    occurrence_placement_available = false;
    if (sibling_component) {
        // DEV-089 T1: the sibling is an already placed component, so its
        // occurrence placement maps assembly coordinates into that part's frame.
        // Only the assembly side uses this window; the moving component is
        // resolved with it cleared so its pose is never guessed.
        CK(ProAsmcompPositionGet(sibling_component, occurrence_placement));
        occurrence_placement_available = true;
    }
    try {
        local = resolve(reference);
    } catch (...) {
        occurrence_placement_available = saved_placement;
        memcpy(occurrence_placement, saved_matrix, sizeof(ProMatrix));
        board = saved;
        aliases = saved_aliases;
        throw;
    }
    occurrence_placement_available = saved_placement;
    memcpy(occurrence_placement, saved_matrix, sizeof(ProMatrix));
    board = saved;
    aliases = saved_aliases;
    ProModelitem mi;
    CK(ProSelectionModelitemGet(local, &mi));
    ProSelectionFree(&local);
    ProIdTable ids = {};
    int levels = 0;
    if (sibling_component) {
        ids[0] = sibling_component->id;
        levels = 1;
    }
    ProAsmcomppath context;
    CK(ProAsmcomppathInit((ProSolid)board, ids, levels, &context));
    ProSelection result;
    CK(ProSelectionAlloc(&context, &mi, &result));
    return result;
}
static ProDatumside constraint_side(const J &spec, const char *key) {
    std::string value = spec.value(key, "yellow");
    if (value == "yellow")
        return PRO_DATUM_SIDE_YELLOW;
    if (value == "red")
        return PRO_DATUM_SIDE_RED;
    if (value == "none")
        return PRO_DATUM_SIDE_NONE;
    throw std::runtime_error(std::string(key) + " must be yellow, red or none");
}
// DEV-092/T4: the constraint slot that failed. A pre-parse error is knowable
// and carries its 0-based index, requested type and stage; a whole-group solve
// failure carries no index (the kernel reports only the group) and keeps the
// raw Toolkit code instead of inventing a redundant/conflicting item.
struct AssemblyConstraintFailure {
    bool active = false;
    int index = -1;
    std::string type;
    std::string stage;
    std::string reason;
};
static AssemblyConstraintFailure last_constraint_failure;

static J constraint_reference(ProSelection ref);
static J inspect_constraints(ProAsmcomp *comp);

struct PendingConstraintPlacement {
    int operation_index;
    J expected;
    std::vector<int> planar_slots;
};
static std::map<int, PendingConstraintPlacement> pending_constraint_placements;
static J constraint_placement_failure;

struct ConstraintSelection {
    ProSelection value;
    ~ConstraintSelection() {
        ProSelectionFree(&value);
    }
};

struct ConstraintArray {
    ProAsmcompconstraint *value = nullptr;
    ~ConstraintArray() {
        if (value)
            ProAsmcompconstraintArrayFree(value);
    }
};

static bool planar_constraint_reference(ProSelection selection) {
    ProModelitem item;
    CK(ProSelectionModelitemGet(selection, &item));
    if (item.type != PRO_SURFACE)
        return false;
    ProGeomitemdata *data = nullptr;
    CK(ProGeomitemdataGet(&item, &data));
    const auto *shape = data ? data->data.p_surface_data : nullptr;
    const bool readable = shape != nullptr;
    const bool planar = readable && shape->type == PRO_SRF_PLANE;
    if (data)
        ProGeomitemdataFree(&data);
    if (!readable)
        throw std::runtime_error("Cannot determine constraint surface geometry");
    return planar;
}

static J constraint_input_reference(ProSelection selection) {
    J result = constraint_reference(selection);
    if (!result.is_object() || !result.contains("component_path"))
        throw std::runtime_error("Cannot read resolved constraint reference identity");
    return result;
}

static mechdog_constraints::PlacementPlane constraint_plane(const J &reference, ProDatumside side,
                                                            double owner_scale) {
    const J &path = reference.at("component_path");
    ProMdl owner = board;
    ProMatrix transform = {};
    for (int i = 0; i < 4; ++i)
        transform[i][i] = 1.0;
    if (!path.empty()) {
        if (path.size() != 1)
            throw std::runtime_error("Cannot measure a constraint with a nested reference");
        ProAsmcomp instance;
        CK(ProModelitemInit(board, path.at(0).get<int>(), PRO_FEATURE, &instance));
        CK(ProAsmcompMdlGet(&instance, &owner));
        CK(component_to_assembly_transform(&instance, transform));
        if (!matrix_entries_finite(transform))
            throw std::runtime_error("Cannot measure a non-finite component transform");
    }
    ProGeomitem item;
    CK(ProModelitemInit(owner, reference.at("id").get<int>(), PRO_SURFACE, &item));
    ProGeomitemdata *data = nullptr;
    CK(ProGeomitemdataGet(&item, &data));
    const auto *shape = data ? data->data.p_surface_data : nullptr;
    const bool planar = shape && shape->type == PRO_SRF_PLANE;
    ProPlanedata plane = {};
    ProSurfaceOrient orientation = PRO_SURF_ORIENT_NONE;
    if (planar) {
        plane = shape->srf_shape.plane;
        orientation = shape->orient;
    }
    if (data)
        ProGeomitemdataFree(&data);
    if (!planar)
        throw std::runtime_error("Constraint reference no longer resolves to a plane");
    ProFeature feature_owner;
    CK(ProGeomitemFeatureGet(&item, &feature_owner));
    ProFeattype feature_type;
    CK(ProFeatureTypeGet(&feature_owner, &feature_type));
    const bool datum = feature_type == PRO_FEAT_DATUM;
    double direction;
    if (datum) {
        if (side == PRO_DATUM_SIDE_NONE)
            throw std::runtime_error(
                "Datum plane constraint requires an explicit yellow or red side");
        direction = side == PRO_DATUM_SIDE_RED ? -1.0 : 1.0;
    } else {
        if (orientation == PRO_SURF_ORIENT_NONE)
            throw std::runtime_error("Cannot determine the planar surface orientation");
        direction = orientation == PRO_SURF_ORIENT_IN ? -1.0 : 1.0;
    }
    mechdog_constraints::PlacementPlane result = {};
    transform_point(transform, plane.origin, result.origin.data());
    for (int column = 0; column < 3; ++column)
        for (int row = 0; row < 3; ++row)
            result.normal[column] += plane.e3[row] * transform[row][column];
    result.origin = scale(result.origin, owner_scale);
    result.normal = normalized(scale(result.normal, direction));
    // A red datum flips the facing normal. Creo's offset is signed along the
    // underlying datum normal for both mate_offset and align_offset.
    if (datum)
        result.offset_axis_sign = direction;
    return result;
}

static bool constraint_readback_matches(const J &expected, const J &actual, double owner_scale) {
    if (!actual.is_object() || expected.at("type") != actual.value("type", -1))
        return false;
    for (const char *field :
         {"assembly_reference", "component_reference", "assembly_side", "component_side"})
        if (expected.at(field) != actual.value(field, J(nullptr)))
            return false;
    const int type = expected.at("type").get<int>();
    if (type != PRO_ASM_MATE_OFF && type != PRO_ASM_ALIGN_OFF)
        return true;
    const double offset = actual.value("offset", std::numeric_limits<double>::quiet_NaN());
    return std::abs(expected.at("offset_mm").get<double>() - offset * owner_scale) <=
           mechdog_constraints::plane_distance_tolerance_mm;
}

static void verify_constraint_placement(ProAsmcomp *component,
                                        const PendingConstraintPlacement &pending,
                                        const char *phase, J &evidence) {
    using namespace mechdog_constraints;
    last_constraint_failure = {true, -1, "", phase, "placement_unverified"};
    evidence = {{"component_id", component->id},
                {"phase", phase},
                {"scope", "planar"},
                {"constraint_count", pending.expected.size()},
                {"placement_matches_constraints", nullptr},
                {"distance_tolerance_mm", plane_distance_tolerance_mm},
                {"angle_tolerance_deg", plane_angle_tolerance_deg},
                {"measured_count", 0},
                {"max_distance_error_mm", nullptr},
                {"max_angle_error_deg", nullptr},
                {"residuals", J::array()}};
    const MillimeterScale owner_scale = length_scale_to_mm(board, inspect_length_units(board));
    if (!owner_scale.known)
        throw std::runtime_error("Cannot verify planar constraints with unknown assembly units");
    const J actual = inspect_constraints(component);
    if (actual.size() != pending.expected.size()) {
        last_constraint_failure.reason = "constraint_readback_mismatch";
        throw std::runtime_error("Stored constraint count differs from the requested group");
    }
    for (size_t i = 0; i < pending.expected.size(); ++i) {
        if (!constraint_readback_matches(pending.expected[i], actual[i], owner_scale.scale)) {
            last_constraint_failure.index = (int)i;
            last_constraint_failure.type = pending.expected[i].at("type_name").get<std::string>();
            last_constraint_failure.reason = "constraint_readback_mismatch";
            throw std::runtime_error("Stored constraint type, reference, side or offset differs "
                                     "from the requested group");
        }
    }
    ProMatrix transform = {};
    CK(component_to_assembly_transform(component, transform));
    if (!matrix_entries_finite(transform))
        throw std::runtime_error("Cannot verify planar constraints with a non-finite pose");
    evidence["transform"] = matrix_json(transform);
    double max_distance = 0, max_angle = 0;
    int failed = -1;
    for (int index : pending.planar_slots) {
        const J &row = actual.at(index);
        const J &input = pending.expected.at(index);
        const std::string type = input.at("type_name").get<std::string>();
        last_constraint_failure.index = index;
        last_constraint_failure.type = type;
        const auto a =
            constraint_plane(row.at("assembly_reference"),
                             (ProDatumside)row.at("assembly_side").get<int>(), owner_scale.scale);
        const auto b =
            constraint_plane(row.at("component_reference"),
                             (ProDatumside)row.at("component_side").get<int>(), owner_scale.scale);
        const bool mate = type == "mate" || type == "mate_offset";
        const auto residual = plane_residual(a, b, mate, input.at("offset_mm").get<double>());
        if (!residual.known())
            throw std::runtime_error("Planar constraint residual is not finite");
        max_distance = std::max(max_distance, std::abs(residual.distance_mm));
        max_angle = std::max(max_angle, residual.angle_deg);
        evidence["residuals"].push_back({{"index", index},
                                         {"type", type},
                                         {"signed_distance_error_mm", residual.distance_mm},
                                         {"angle_error_deg", residual.angle_deg}});
        evidence["measured_count"] = evidence["residuals"].size();
        evidence["max_distance_error_mm"] = max_distance;
        evidence["max_angle_error_deg"] = max_angle;
        if (!residual.matches() && failed < 0)
            failed = index;
    }
    evidence["placement_matches_constraints"] = failed < 0;
    if (failed >= 0) {
        last_constraint_failure.index = failed;
        last_constraint_failure.type =
            pending.expected.at(failed).at("type_name").get<std::string>();
        last_constraint_failure.reason = "placement_mismatch";
        throw std::runtime_error(
            "The component pose does not satisfy the stored planar constraints");
    }
    last_constraint_failure = AssemblyConstraintFailure();
}

static J component_constraints(ProAsmcomp *c, const J &constraints) {
    last_constraint_failure = AssemblyConstraintFailure();
    last_constraint_failure.active = true;
    last_constraint_failure.reason = "constraint_rejected";
    ConstraintArray list;
    CK(ProArrayAlloc(0, sizeof(ProAsmcompconstraint), 1, (ProArray *)&list.value));
    PendingConstraintPlacement pending{operation_position, J::array(), {}};
    std::map<std::string, ProAsmcompConstrType> types = {{"mate", PRO_ASM_MATE},
                                                         {"align", PRO_ASM_ALIGN},
                                                         {"mate_offset", PRO_ASM_MATE_OFF},
                                                         {"align_offset", PRO_ASM_ALIGN_OFF},
                                                         {"insert", PRO_ASM_INSERT},
                                                         {"csys", PRO_ASM_CSYS}};
    for (size_t i = 0; i < constraints.size(); i++) {
        auto spec = constraints[i];
        last_constraint_failure.index = (int)i;
        const std::string type = spec.value("type", "");
        last_constraint_failure.type = type;
        last_constraint_failure.stage = "type";
        auto found = types.find(type);
        if (found == types.end())
            throw std::runtime_error("Unsupported assembly constraint type: " + type);
        // DEV-089 T2 / BUG-041 backstop: PRO_ASM_MATE/PRO_ASM_ALIGN/INSERT/CSYS
        // carry no offset, so a stored value would be read as zero and the pose
        // would not match the request. The Python contract rejects this first.
        last_constraint_failure.stage = "offset";
        const double requested_offset = spec.value("offset", 0.0);
        if ((type == "mate" || type == "align" || type == "insert" || type == "csys") &&
            fabs(requested_offset) > 1e-12)
            throw std::runtime_error("Assembly constraint type '" + type +
                                     "' has no offset; use mate_offset or align_offset instead "
                                     "of storing a value the kernel ignores");
        last_constraint_failure.stage = "self_reference";
        if (spec.contains("assembly_component") && !spec.at("assembly_component").is_null() &&
            feature_id(spec.at("assembly_component")) == c->id)
            throw std::runtime_error("A component constraint cannot reference its own component "
                                     "as the assembly side");
        last_constraint_failure.stage = "allocation";
        ProAsmcompconstraint entry = nullptr;
        CK(ProAsmcompconstraintAlloc(&entry));
        ProError appended = ProArrayObjectAdd((ProArray *)&list.value, -1, 1, &entry);
        if (appended)
            ProAsmcompconstraintFree(entry);
        check(appended, "ProArrayObjectAdd");
        CK(ProAsmcompconstraintTypeSet(entry, found->second));
        last_constraint_failure.stage = "reference";
        ConstraintSelection a{assembly_reference(spec)};
        ConstraintSelection b{component_reference(c, spec["component_reference"])};
        // FEAT-068 A1: resolved selector references must be the surface type
        // their relationship requires, not merely something the selector shape
        // allowed.
        last_constraint_failure.stage = "surface_type";
        // BUG-136: the mate/align families are planar relations; only insert is
        // coaxial. The old code checked "type == mate" here, so every mate_offset
        // was validated as if it needed a cylinder and a rejected mate_offset was
        // reported with the concentric/insert wording.
        const bool plane_required =
            type == "mate" || type == "mate_offset" || type == "align" || type == "align_offset";
        const bool cylinder_required = type == "insert";
        if (plane_required || cylinder_required) {
            if (spec["assembly_reference"].value("kind", std::string()) == "geometry_selector")
                require_constraint_surface_type(a.value, "assembly_reference", plane_required,
                                                spec["assembly_reference"], type);
            if (spec["component_reference"].value("kind", std::string()) == "geometry_selector")
                require_constraint_surface_type(b.value, "component_reference", plane_required,
                                                spec["component_reference"], type);
        }
        if (plane_required && planar_constraint_reference(a.value) &&
            planar_constraint_reference(b.value))
            pending.planar_slots.push_back((int)i);
        last_constraint_failure.stage = "side";
        const ProDatumside assembly_side = constraint_side(spec, "assembly_side");
        const ProDatumside component_side = constraint_side(spec, "component_side");
        CK(ProAsmcompconstraintAsmreferenceSet(entry, a.value, assembly_side));
        CK(ProAsmcompconstraintCompreferenceSet(entry, b.value, component_side));
        pending.expected.push_back({{"type", (int)found->second},
                                    {"type_name", type},
                                    {"assembly_reference", constraint_input_reference(a.value)},
                                    {"component_reference", constraint_input_reference(b.value)},
                                    {"assembly_side", (int)assembly_side},
                                    {"component_side", (int)component_side},
                                    {"offset_mm", requested_offset}});
        last_constraint_failure.stage = "offset_write";
        CK(ProAsmcompconstraintOffsetSet(entry, requested_offset));
    }
    // The kernel sets or solves the whole array at once: a failure here names no
    // individual item, so the index stays empty and the raw code is preserved.
    last_constraint_failure.stage = "solve";
    last_constraint_failure.reason = "solver_failed";
    last_constraint_failure.index = -1;
    last_constraint_failure.type.clear();
    CK(ProAsmcompConstraintsSet(nullptr, c, list.value));
    pending_constraint_placements.erase(c->id);
    last_constraint_failure = AssemblyConstraintFailure();
    if (pending.planar_slots.empty())
        return nullptr;
    constraint_placement_failure = nullptr;
    verify_constraint_placement(c, pending, "after_write", constraint_placement_failure);
    pending_constraint_placements.emplace(c->id, std::move(pending));
    J evidence = std::move(constraint_placement_failure);
    constraint_placement_failure = nullptr;
    return evidence;
}
// T09: a replay plan binds the source revision and file digest. The Python
// admission already re-read the registry and file bytes; the native executor
// re-checks the revision it actually received before loading the source so a
// plan cannot silently rebuild from a different revision.
static void verify_rebuild_binding(const J &op, const J &source) {
    if (!op.contains("rebuild_binding") || op.at("rebuild_binding").is_null())
        return;
    const J &binding = op.at("rebuild_binding");
    if (!binding.is_object())
        throw std::runtime_error("rebuild_binding must be an object");
    const std::string model_id = op.at("source_model_id").get<std::string>();
    if (binding.value("source_model_id", "") != model_id)
        throw std::runtime_error(
            "Rebuild binding names a different source model than source_model_id");
    const int bound = binding.value("source_revision", -1);
    const int current = source.value("revision", -1);
    if (bound != current)
        throw std::runtime_error("Rebuild source revision changed after planning (bound " +
                                 std::to_string(bound) + ", current " + std::to_string(current) +
                                 "); collect a new snapshot and plan again instead of rebuilding "
                                 "from a different revision");
}
// R05 (BUG-045/FEAT-012): the placement receipt names the row-vector convention
// and reports the transform the kernel actually stored — a fresh query, never a
// copy of the requested pose. An unreadable transform stays null with its raw
// query code instead of echoing the request as if it had been measured.
static J assembly_pose_receipt(ProAsmcomp *component, const J &op) {
    ProMatrix position = {};
    const ProError code = component_to_assembly_transform(component, position);
    auto units = inspect_length_units((ProMdl)board);
    MillimeterScale scale = length_scale_to_mm((ProMdl)board, units);
    // BUG-133/FEAT-012: name the request's own convention and the effective
    // admission tolerance so the receipt and the gate cannot disagree.
    return {{"rotation_convention", assembly_rotation_convention()},
            {"input_rotation_convention", assembly_input_convention(op)},
            {"rotation_tolerance", assembly_effective_tolerance(op)},
            {"transform", code ? J(nullptr) : matrix_json(position)},
            {"transform_source", "component_to_assembly"},
            {"transform_code", (int)code},
            {"length_unit", length_unit_json(units, scale)}};
}
static void assemble_component(const J &op) {
    ProMatrix position;
    assembly_rigid_transform(op, position);
    J source = component_sources.at(op["source_model_id"].get<std::string>());
    verify_rebuild_binding(op, source);
    ProPath file;
    path(file, wide(source["part_file"]));
    ProMdl child;
    CK(ProMdlFiletypeLoad(file, PRO_MDLFILE_UNUSED, PRO_B_FALSE, &child));
    ProMdl owner = board;
    board = child;
    try {
        verify_saved(source["inspection"], inspection());
    } catch (...) {
        board = owner;
        throw;
    }
    board = owner;
    // Assembly backups change component origins. Isolate a revision snapshot so
    // inserting a component never moves the separately editable source model.
    // BUG-156: this now applies to a nested assembly too; the copy keeps the
    // source assembly's own file, name and component edits untouched.
    ProMdlType child_type;
    CK(ProMdlTypeGet(child, &child_type));
    // The receipt names the measured source type and, for an assembly, the
    // direct component count seen by the saved-inspection verification above.
    const char *source_model_type = "other";
    int source_component_count = 0;
    if (child_type == PRO_MDL_ASSEMBLY) {
        source_model_type = "assembly";
        for (const auto &item : gfeatures)
            if (item["type"].get<int>() == PRO_FEAT_COMPONENT)
                source_component_count++;
    } else if (child_type == PRO_MDL_PART) {
        ProMdlsubtype subtype;
        source_model_type =
            (!ProMdlSubtypeGet(child, &subtype) && subtype == PROMDLSTYPE_PART_SHEETMETAL)
                ? "sheetmetal"
                : "part";
    }
    // T13: this exact string is the copy's identity and the stem Creo writes on
    // Backup (c_<job16>_<n>.prt.N). It is captured before the copy call because
    // ProMdlnameCopy takes a non-const name buffer, and it is recorded so the
    // bundle looks the file up from the same source as the file name instead of
    // a name read back later.
    std::wstring token = std::filesystem::path(generic_job).filename().wstring();
    wchar_t copy_text[PRO_MDLNAME_SIZE] = {};
    swprintf_s(copy_text, L"c_%s_%u", token.substr(0, 16).c_str(),
               (unsigned)generated_identity_index());
    const std::wstring snapshot(copy_text);
    ProMdlName copy_name;
    wcscpy_s(copy_name, snapshot.c_str());
    ProMdl copy;
    CK(ProMdlnameCopy(child, copy_name, &copy));
    child = copy;
    ProAsmcomp comp;
    CK(ProAsmcompAssemble((ProAssembly)board, (ProSolid)child, position, &comp));
    component_aliases_in_flight[comp.id] = source["aliases"];
    std::string placement = op.value("placement", "fixed");
    J constraint_placement = nullptr;
    if (placement == "fixed")
        fix_component(&comp);
    else if (placement == "constraints")
        constraint_placement = component_constraints(&comp, op["constraints"]);
    else if (placement == "packaged") {
        // FEAT-088: keep the supplied transform from ProAsmcompAssemble with no constraints.
    } else {
        ProAsmcompconstraint *list = nullptr;
        CK(ProArrayAlloc(1, sizeof(ProAsmcompconstraint), 1, (ProArray *)&list));
        CK(ProAsmcompconstraintAlloc(&list[0]));
        CK(ProAsmcompconstraintTypeSet(list[0], PRO_ASM_DEF_PLACEMENT));
        ProError e = ProAsmcompConstraintsSet(nullptr, &comp, list);
        ProAsmcompconstraintArrayFree(list);
        check(e, "DefaultPlacement");
    }
    ProName name;
    wcscpy_s(name, wide(op["label"]).c_str());
    CK(ProModelitemNameSet(&comp, name));
    J pose_receipt = assembly_pose_receipt(&comp, op);
    pose_receipt["placement"] = placement;
    if (!constraint_placement.is_null())
        pose_receipt["constraint_placement"] = std::move(constraint_placement);
    {
        ProAsmcompconstraint *actual_cs = nullptr;
        int actual_count = 0;
        ProError cs_code = ProAsmcompConstraintsWithDtmOrientGet(&comp, &actual_cs);
        if (cs_code == PRO_TK_NO_ERROR && actual_cs) {
            ProArraySizeGet((ProArray)actual_cs, &actual_count);
            ProAsmcompconstraintArrayFree(actual_cs);
        } else if (cs_code == PRO_TK_E_NOT_FOUND) {
            actual_count = 0;
        }
        pose_receipt["constraint_count"] = actual_count;
    }
    stage_operation_result(pose_receipt);
    J receipt = {{"source_model_id", op["source_model_id"]},
                 {"source_revision", source["revision"]},
                 {"source_model_type", source_model_type},
                 {"placement", placement},
                 {"source_snapshot", true},
                 {"snapshot_name", utf8(std::filesystem::path(snapshot))},
                 {"component_aliases", source["aliases"]}};
    if (child_type == PRO_MDL_ASSEMBLY)
        receipt["component_count"] = source_component_count;
    remember(op, comp, receipt);
}
static J constraint_reference(ProSelection ref) {
    if (!ref)
        return nullptr;
    ProModelitem mi;
    if (ProSelectionModelitemGet(ref, &mi))
        return nullptr;
    // BUG-070: the deprecated ProMdlNameGet left an uninitialized ProName
    // untouched and stale bytes surfaced as a garbled model name. The
    // successor fills a zeroed buffer (see worker.cpp).
    ProMdlName owner = {};
    CK(ProMdlMdlnameGet(mi.owner, owner));
    J result = {{"id", mi.id}, {"type", (int)mi.type}, {"owner", utf8(owner)}};
    ProAsmcomppath context;
    if (!ProSelectionAsmcomppathGet(ref, &context)) {
        J ids = J::array();
        for (int i = 0; i < context.table_num; i++)
            ids.push_back(context.comp_id_table[i]);
        result["component_path"] = ids;
    }
    return result;
}
static J inspect_constraints(ProAsmcomp *comp) {
    ConstraintArray list;
    ProError collected = ProAsmcompConstraintsWithDtmOrientGet(comp, &list.value);
    if (collected == PRO_TK_E_NOT_FOUND)
        return J::array();
    check(collected, "CollectComponentConstraints");
    int n = 0;
    CK(ProArraySizeGet((ProArray)list.value, &n));
    J result = J::array();
    for (int i = 0; i < n; i++) {
        ProAsmcompConstrType type;
        CK(ProAsmcompconstraintTypeGet(list.value[i], &type));
        J item = {{"type", (int)type}};
        // Keep the numeric SDK code and add the shared readable symbol; an
        // unrecognized code stays numeric with an explicit "unknown" symbol.
        const char *type_name = assembly_constraint_type_name((int)type);
        item["type_name"] = type_name ? type_name : "unknown";
        if (type == PRO_ASM_FIX || type == PRO_ASM_DEF_PLACEMENT) {
            result.push_back(item);
            continue;
        }
        double offset = 0;
        if (!ProAsmcompconstraintOffsetGet(list.value[i], &offset))
            item["offset"] = offset;
        ProSelection r = nullptr;
        ProDatumside side;
        if (!ProAsmcompconstraintAsmreferenceGet(list.value[i], &r, &side) && r) {
            item["assembly_reference"] = constraint_reference(r);
            item["assembly_side"] = (int)side;
            ProSelectionFree(&r);
        }
        r = nullptr;
        if (!ProAsmcompconstraintCompreferenceGet(list.value[i], &r, &side) && r) {
            item["component_reference"] = constraint_reference(r);
            item["component_side"] = (int)side;
            ProSelectionFree(&r);
        }
        result.push_back(item);
    }
    return result;
}
static J assembly_inspection() {
    J components = J::array();
    for (auto item : gfeatures)
        if (item["type"].get<int>() == PRO_FEAT_COMPONENT) {
            ProAsmcomp comp;
            CK(ProModelitemInit(board, item["id"], PRO_FEATURE, &comp));
            ProMdl child = nullptr;
            ProError child_code = ProAsmcompMdlGet(&comp, &child);
            if (child_code || !child) {
                // FEAT-052: an unresolvable component model cannot be queried
                // for appearance; the record keeps the three-state shape with
                // the raw model query code instead of a fabricated state.
                components.push_back({{"feature_id", comp.id},
                                      {"model_name", nullptr},
                                      {"model_type", nullptr},
                                      {"missing", true},
                                      {"model_query_code", (int)child_code},
                                      {"appearance",
                                       {{"state", "query_failed"},
                                        {"rgb", nullptr},
                                        {"query_code", (int)child_code}}}});
                continue;
            }
            ProMdlType child_type;
            CK(ProMdlTypeGet(child, &child_type));
            // BUG-070: the deprecated ProMdlNameGet left an uninitialized
            // ProName untouched and stale bytes surfaced as a garbled model
            // name. The successor fills a zeroed buffer (see worker.cpp).
            ProMdlName name = {};
            ProError name_code = ProMdlMdlnameGet(child, name);
            if (name_code) {
                components.push_back({{"feature_id", comp.id},
                                      {"model_name", nullptr},
                                      {"model_type", nullptr},
                                      {"missing", true},
                                      {"model_query_code", (int)name_code},
                                      {"appearance",
                                       {{"state", "query_failed"},
                                        {"rgb", nullptr},
                                        {"query_code", (int)name_code}}}});
                continue;
            }
            ProMatrix position;
            CK(component_to_assembly_transform(&comp, position));
            ProMatrix initial;
            CK(ProAsmcompPositionGet(&comp, initial));
            J matrix = J::array();
            J initial_matrix = J::array();
            for (int i = 0; i < 4; i++) {
                matrix.push_back(
                    J::array({position[i][0], position[i][1], position[i][2], position[i][3]}));
                initial_matrix.push_back(
                    J::array({initial[i][0], initial[i][1], initial[i][2], initial[i][3]}));
            }
            ProBoolean packaged = PRO_B_FALSE, under = PRO_B_FALSE;
            ProAsmcompIsPackaged(&comp, &packaged);
            ProAsmcompIsUnderconstrained(&comp, &under);
            components.push_back(
                {{"feature_id", comp.id},
                 {"model_name", utf8(name)},
                 {"model_type", child_type == PRO_MDL_ASSEMBLY ? "assembly" : "part"},
                 {"transform", matrix},
                 {"transform_source", "component_to_assembly"},
                 {"initial_transform", initial_matrix},
                 {"packaged", packaged == PRO_B_TRUE},
                 {"underconstrained", under == PRO_B_TRUE},
                 // FEAT-052: three-state component appearance record
                 // (present / absent / query_failed) with the raw query code.
                 {"appearance", component_appearance_record(&comp, child)},
                 {"constraints", inspect_constraints(&comp)}});
        }
    return components;
}
static void modify_component(const J &op) {
    ProAsmcomp comp = feature(op["component"]);
    ProFeattype type;
    CK(ProFeatureTypeGet(&comp, &type));
    if (type != PRO_FEAT_COMPONENT)
        throw std::runtime_error("Reference is not an assembly component");
    std::string action = op["op"];
    if (action == "component_constraints") {
        J placement = component_constraints(&comp, op["constraints"]);
        if (!placement.is_null())
            stage_operation_result({{"constraint_placement", std::move(placement)}});
    } else if (action == "component_placement") {
        ProMatrix position;
        assembly_rigid_transform(op, position);
        CK(ProAsmcompAllConstrRemove(&comp));
        CK(ProAsmcompPositionSet(nullptr, &comp, position));
        fix_component(&comp);
        pending_constraint_placements.erase(comp.id);
        stage_operation_result(assembly_pose_receipt(&comp, op));
    } else {
        int *ids = nullptr;
        ProFeatureDeleteOptions *options = nullptr;
        CK(ProArrayAlloc(1, sizeof(int), 1, (ProArray *)&ids));
        ids[0] = comp.id;
        CK(ProArrayAlloc(1, sizeof(ProFeatureDeleteOptions), 1, (ProArray *)&options));
        options[0] = PRO_FEAT_DELETE_NO_OPTS;
        ProError e = ProFeatureWithoptionsDelete((ProSolid)board, ids, options, PRO_REGEN_NO_FLAGS);
        ProArrayFree((ProArray *)&ids);
        ProArrayFree((ProArray *)&options);
        check(e, "RemoveComponent");
        pending_constraint_placements.erase(comp.id);
        std::vector<std::string> obsolete;
        for (auto it = aliases.begin(); it != aliases.end(); ++it)
            if (it.value()["feature_id"] == comp.id)
                obsolete.push_back(it.key());
        for (auto key : obsolete)
            aliases.erase(key);
    }
}

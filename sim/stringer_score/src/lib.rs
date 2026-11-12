//! stringer_score: pinhole projection of agent capsules against logged camera params.
//! Pure integer math; every output is an integer in 0..=1000 (per-mille) unless noted.
//! All weights and thresholds come from data/scoring/weights.json (see `weights`).
#![forbid(unsafe_code)]
#![deny(clippy::disallowed_types, clippy::disallowed_methods)]

pub mod fx;
pub mod weights;
use fx::{atan2_md, cos_md, len3, log2_milli, sin_md, ONE};
pub use weights::{ByPosture, Ramp, Weights};

/// 36 x 24 mm sensor, in microns.
pub const SENSOR_W_UM: i64 = 36_000;
pub const SENSOR_H_UM: i64 = 24_000;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Camera {
    pub pos: [i32; 3],
    pub yaw_md: i32,
    pub pitch_md: i32,
    /// Rotation about the view axis; + = camera turned clockwise as seen from behind it.
    pub roll_md: i32,
    /// Camera yaw rate during the exposure (+ = swinging right).
    pub yaw_rate_md_s: i32,
    pub focal_mm: i32,
    pub focus_cm: i32,
    pub aperture_x10: i32,
    pub shutter_denom: i32,
    pub iso: i32,
    /// Handheld steadiness from posture: 1000 = standing.
    pub shake_pm: i32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Capsule {
    pub id: u16,
    pub base: [i32; 3],
    pub radius_cm: i32,
    pub height_cm: i32,
    pub vel_cm_s: [i32; 2],
    pub yaw_md: i32,
    pub weight_pm: i32,
    pub has_face: bool,
    /// This person is at the instant of a visible change (H3): seized, hands up, falling, breaking into a run.
    pub apex: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Scene {
    pub moment_pm: i32,
    pub scene_ev_milli: i32,
    /// The street is in chaos (weights blur.action_stages): subject blur reads as energy.
    pub action: bool,
    /// Timing credit when the main subject is at its instant (Capsule.apex); never lowers the stage's own value.
    pub apex_moment_pm: i32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct ShotScore {
    pub score: i32,
    pub subject_pm: i32,
    pub face_pm: i32,
    pub timing_pm: i32,
    pub focus_pm: i32,
    /// 0..=1000 + blur.bonus_cap_pm: above 1000 = the blur helps the picture.
    pub blur_pm: i32,
    pub exposure_pm: i32,
    pub horizon_pm: i32,
    /// Closeness to the main subject by distance alone (H2): a long lens can't buy it.
    pub proximity_pm: i32,
    pub subjects_visible: u16,
    pub primary: Option<u16>,
    /// Handheld-shake smear on the negative for this exposure, µm: the exact value the blur term used. The
    /// renderer draws this smear (ShotResult.shake_um), so the photograph and its score can't disagree (D27).
    pub shake_um: i32,
}

/// Camera basis vectors scaled by ONE. UE convention: yaw 0 = +X, yaw 90 = +Y, right = +Y at yaw 0.
#[derive(Clone, Copy, Debug)]
pub struct Basis {
    pub fwd: [i64; 3],
    pub right: [i64; 3],
    pub up: [i64; 3],
}

pub fn basis(yaw_md: i32, pitch_md: i32, roll_md: i32) -> Basis {
    let (sy, cy) = (sin_md(yaw_md) as i64, cos_md(yaw_md) as i64);
    let (sp, cp) = (sin_md(pitch_md) as i64, cos_md(pitch_md) as i64);
    let right = [-sy, cy, 0];
    let up = [-sp * cy / ONE, -sp * sy / ONE, cp];
    let (sr, cr) = (sin_md(roll_md) as i64, cos_md(roll_md) as i64);
    let mix = |a: [i64; 3], ka: i64, b: [i64; 3], kb: i64| {
        [
            (a[0] * ka + b[0] * kb) / ONE,
            (a[1] * ka + b[1] * kb) / ONE,
            (a[2] * ka + b[2] * kb) / ONE,
        ]
    };
    Basis {
        fwd: [cp * cy / ONE, cp * sy / ONE, sp],
        right: mix(right, cr, up, -sr),
        up: mix(right, sr, up, cr),
    }
}

fn dot(a: [i64; 3], b: [i64; 3]) -> i64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

/// Point in camera space: (right_cm, up_cm, depth_cm).
pub fn to_cam(b: &Basis, cam: [i32; 3], p: [i32; 3]) -> [i64; 3] {
    let r = [
        (p[0] - cam[0]) as i64,
        (p[1] - cam[1]) as i64,
        (p[2] - cam[2]) as i64,
    ];
    [
        dot(r, b.right) / ONE,
        dot(r, b.up) / ONE,
        dot(r, b.fwd) / ONE,
    ]
}

/// Projected capsule: bbox on the sensor in microns, origin at centre, +x right, +y up.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Projected {
    pub bbox_um: [i64; 4],
    pub depth_cm: i64,
}

pub fn project_capsule(cam: &Camera, b: &Basis, c: &Capsule) -> Option<Projected> {
    let bot = to_cam(b, cam.pos, c.base);
    let top = to_cam(b, cam.pos, [c.base[0], c.base[1], c.base[2] + c.height_cm]);
    let near = bot[2].min(top[2]);
    if near < 50 {
        return None;
    }
    let f = cam.focal_mm as i64 * 1000;
    let r = c.radius_cm as i64;
    let px = |v: i64, d: i64| f * v / d;
    let xs = [
        px(bot[0] - r, bot[2]),
        px(bot[0] + r, bot[2]),
        px(top[0] - r, top[2]),
        px(top[0] + r, top[2]),
    ];
    let ys = [
        px(bot[1] - r, bot[2]),
        px(bot[1] + r, bot[2]),
        px(top[1] - r, top[2]),
        px(top[1] + r, top[2]),
    ];
    let yb = if b.right[2] == 0 {
        // Level camera: the capsule's vertical extent is its axis, as in v0.
        [px(bot[1], bot[2]), px(top[1], top[2])]
    } else {
        [*ys.iter().min().unwrap(), *ys.iter().max().unwrap()]
    };
    let xb = if b.right[2] == 0 {
        [*xs.iter().min().unwrap(), *xs.iter().max().unwrap()]
    } else {
        // Rolled: the axis leans across the frame; widen by the radius both ways.
        let ax = [px(bot[0], bot[2]), px(top[0], top[2])];
        let rr = f * r / near;
        [ax[0].min(ax[1]) - rr, ax[0].max(ax[1]) + rr]
    };
    Some(Projected {
        bbox_um: [xb[0], yb[0].min(yb[1]), xb[1], yb[0].max(yb[1])],
        depth_cm: (bot[2] + top[2]) / 2,
    })
}

/// Fraction of the bbox area that lands on the sensor.
pub fn in_frame_pm(p: &Projected) -> i32 {
    let [x0, y0, x1, y1] = p.bbox_um;
    let area = ((x1 - x0).max(1) as i128) * ((y1 - y0).max(1) as i128);
    let cx0 = x0.max(-SENSOR_W_UM / 2);
    let cx1 = x1.min(SENSOR_W_UM / 2);
    let cy0 = y0.max(-SENSOR_H_UM / 2);
    let cy1 = y1.min(SENSOR_H_UM / 2);
    if cx1 <= cx0 || cy1 <= cy0 {
        return 0;
    }
    (((cx1 - cx0) as i128 * (cy1 - cy0) as i128 * 1000) / area) as i32
}

/// Thin-lens circle of confusion on the negative, microns.
pub fn coc_um(focal_mm: i32, aperture_x10: i32, focus_cm: i32, dist_cm: i64) -> i64 {
    let f = focal_mm as i128 * 1000;
    let s = focus_cm as i128 * 10_000;
    let d = dist_cm as i128 * 10_000;
    let den = aperture_x10.max(1) as i128 * d.max(1) * (s - f).max(1);
    (10 * f * f * (d - s).abs() / den) as i64
}

fn ratio_pm(limit: i64, v: i64) -> i32 {
    if v <= limit {
        1000
    } else {
        (limit * 1000 / v) as i32
    }
}

/// EV100 implied by the settings, milli-EV.
pub fn settings_ev_milli(aperture_x10: i32, shutter_denom: i32, iso: i32) -> i64 {
    let v = (aperture_x10 as u64).pow(2) * shutter_denom.max(1) as u64 * 1024 / iso.max(1) as u64;
    log2_milli(v.max(1)) - 10_000
}

/// Image-plane sweep (um/s) from swinging the camera at `rate_md_s` with focal length `focal_mm`.
pub fn pan_um_s(focal_mm: i32, rate_md_s: i32) -> i64 {
    // f * omega_rad; pi/180000 per milli-degree.
    (focal_mm as i128 * 1000 * rate_md_s as i128 * 3_141_593 / 180_000_000_000) as i64
}

/// Blur term for the primary subject. `subj_um` = subject smear after panning, `bg_um` = background smear
/// from the swing, `shake_um` = handheld shake; all on the negative for this exposure.
pub fn blur_term(w: &Weights, action: bool, subj_um: i64, bg_um: i64, shake_um: i64) -> i32 {
    let limit = w.sharp_limit_um as i64;
    let (base, mut bonus) = if action {
        let tol = w.action_tolerance_limits as i64 * limit;
        let base = ratio_pm(limit, shake_um + (subj_um - tol).max(0));
        let bonus = if subj_um > limit {
            subj_um.min(tol) * w.action_bonus_pm_per_limit as i64 / limit
        } else {
            0
        };
        (base, bonus)
    } else {
        (ratio_pm(limit, shake_um + subj_um), 0)
    };
    if bg_um >= w.pan_min_background_limits as i64 * limit && subj_um <= limit {
        bonus += w.pan_bonus_pm as i64;
    }
    base + bonus.min(w.bonus_cap_pm as i64) as i32
}

pub fn score_shot(
    cam: &Camera,
    caps: &[Capsule],
    scene: &Scene,
    w: &Weights,
    los: &dyn Fn([i32; 3], [i32; 3]) -> bool,
) -> ShotScore {
    let b = basis(cam.yaw_md, cam.pitch_md, cam.roll_md);
    let mut best: Option<(i64, usize, Projected)> = None;
    let mut total_val: i64 = 0;
    let mut visible = 0u16;
    let n_samples = w.los_samples_pm.len() as i64;
    let full_um = SENSOR_H_UM * w.full_size_frame_pm as i64 / 1000;
    for (i, c) in caps.iter().enumerate() {
        let Some(p) = project_capsule(cam, &b, c) else {
            continue;
        };
        let frame = in_frame_pm(&p) as i64;
        if frame == 0 {
            continue;
        }
        let seen = w
            .los_samples_pm
            .iter()
            .filter(|&&h| {
                los(
                    cam.pos,
                    [c.base[0], c.base[1], c.base[2] + c.height_cm * h / 1000],
                )
            })
            .count() as i64;
        if seen == 0 {
            continue;
        }
        visible += 1;
        let h_um = p.bbox_um[3] - p.bbox_um[1];
        let size = (h_um * 1000 / full_um.max(1)).min(1000);
        let val = c.weight_pm as i64 * frame * (seen * 1000 / n_samples) / 1_000_000 * size / 1000;
        total_val += val;
        if best.as_ref().is_none_or(|(bv, _, _)| val > *bv) {
            best = Some((val, i, p));
        }
    }
    let mut out = ShotScore {
        timing_pm: scene.moment_pm.clamp(0, 1000),
        subjects_visible: visible,
        ..Default::default()
    };
    out.horizon_pm = w.pitch.eval(cam.pitch_md.abs()) * w.roll.eval(cam.roll_md.abs()) / 1000;
    let ev_err = (settings_ev_milli(cam.aperture_x10, cam.shutter_denom, cam.iso)
        - scene.scene_ev_milli as i64)
        .abs();
    out.exposure_pm = (1000 - ev_err * w.ev_pm_lost as i64 / 1000).max(0) as i32;
    let shutter = cam.shutter_denom.max(1) as i64;
    let shake_um = w.shake_um as i64 * cam.focal_mm as i64 * cam.shake_pm as i64 / 1000 / shutter;
    let pan = pan_um_s(cam.focal_mm, cam.yaw_rate_md_s);
    out.shake_um = shake_um.min(i32::MAX as i64) as i32;
    if let Some((bv, i, p)) = best {
        let c = &caps[i];
        out.primary = Some(c.id);
        if c.apex {
            out.timing_pm = out.timing_pm.max(scene.apex_moment_pm.clamp(0, 1000));
        }
        out.subject_pm =
            ((bv + (total_val - bv) * w.secondary_share_pm as i64 / 1000).min(1000)) as i32;
        let chest = [
            c.base[0],
            c.base[1],
            c.base[2] + c.height_cm * w.focus_point_pm / 1000,
        ];
        let d = len3(
            (chest[0] - cam.pos[0]) as i64,
            (chest[1] - cam.pos[1]) as i64,
            (chest[2] - cam.pos[2]) as i64,
        );
        out.focus_pm = ratio_pm(
            w.coc_um as i64,
            coc_um(cam.focal_mm, cam.aperture_x10, cam.focus_cm, d),
        );
        let (near, far) = (w.prox_near_cm as i64, w.prox_far_cm as i64);
        out.proximity_pm = ((far - d) * 1000 / (far - near).max(1)).clamp(0, 1000) as i32;
        // Subject image velocity along camera right, minus the sweep from panning with it.
        let v_right = (c.vel_cm_s[0] as i64 * b.right[0] + c.vel_cm_s[1] as i64 * b.right[1]) / ONE;
        let depth = p.depth_cm.max(1);
        let rel = cam.focal_mm as i64 * 1000 * v_right - pan * depth;
        let subj_um = rel.abs() / depth / shutter;
        out.blur_pm = blur_term(w, scene.action, subj_um, pan.abs() / shutter, shake_um);
        if c.has_face {
            let to_cam = atan2_md(
                (cam.pos[1] - c.base[1]) as i64,
                (cam.pos[0] - c.base[0]) as i64,
            );
            out.face_pm = (cos_md(to_cam - c.yaw_md) as i64 * 1000 / ONE).max(0) as i32;
        }
    } else {
        // No subject: only shake and the swing itself smear the frame.
        out.blur_pm = ratio_pm(w.sharp_limit_um as i64, shake_um + pan.abs() / shutter);
    }
    let wsum =
        (w.subject + w.face + w.timing + w.focus + w.blur + w.exposure + w.horizon + w.proximity)
            .max(1) as i64;
    let raw = (w.subject * out.subject_pm
        + w.face * out.face_pm
        + w.timing * out.timing_pm
        + w.focus * out.focus_pm
        + w.blur * out.blur_pm
        + w.exposure * out.exposure_pm
        + w.horizon * out.horizon_pm
        + w.proximity * out.proximity_pm) as i64
        / wsum;
    // No subject, no picture: gate the total by subject strength.
    let floor = w.gate_floor_pm as i64;
    out.score =
        (raw * (floor + (1000 - floor) * out.subject_pm as i64 / 1000) / 1000).min(1000) as i32;
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    fn cam() -> Camera {
        Camera {
            pos: [0, 0, 165],
            yaw_md: 0,
            pitch_md: 0,
            focal_mm: 50,
            focus_cm: 1000,
            aperture_x10: 110,
            shutter_denom: 250,
            iso: 100,
            shake_pm: 1000,
            ..Default::default()
        }
    }

    #[test]
    fn centre_projects_to_centre() {
        let c = cam();
        let b = basis(c.yaw_md, c.pitch_md, 0);
        let p = to_cam(&b, c.pos, [1000, 0, 165]);
        assert_eq!(p, [0, 0, 1000]);
        let p = to_cam(&b, c.pos, [1000, 100, 165]);
        assert_eq!(p[0], 100); // +Y is right at yaw 0
        let b90 = basis(90_000, 0, 0);
        assert_eq!(to_cam(&b90, c.pos, [0, 1000, 165])[2], 1000);
    }

    #[test]
    fn capsule_bbox_matches_pinhole() {
        let c = cam();
        let b = basis(0, 0, 0);
        let cap = Capsule {
            base: [1000, 0, 0],
            radius_cm: 25,
            height_cm: 180,
            ..Default::default()
        };
        let p = project_capsule(&c, &b, &cap).unwrap();
        // 50 mm * 25 cm / 1000 cm = 1.25 mm
        assert_eq!(p.bbox_um, [-1250, -8250, 1250, 750]);
        assert_eq!(in_frame_pm(&p), 1000);
    }

    #[test]
    fn scoring_prefers_sharp_close_subject() {
        let c = cam();
        let near = Capsule {
            id: 1,
            base: [1000, 0, 0],
            radius_cm: 25,
            height_cm: 180,
            yaw_md: 180_000,
            weight_pm: 1000,
            has_face: true,
            apex: false,
            ..Default::default()
        };
        let far = Capsule {
            base: [6000, 0, 0],
            ..near
        };
        let sc = Scene {
            moment_pm: 1000,
            scene_ev_milli: 15_000,
            action: false,
            apex_moment_pm: 1000,
        };
        let w = Weights::embedded();
        let a = score_shot(&c, &[near], &sc, &w, &|_, _| true);
        let f = score_shot(&c, &[far], &sc, &w, &|_, _| true);
        assert!(a.score > f.score, "{a:?} {f:?}");
        assert_eq!(a.face_pm, 1000);
        assert_eq!(a.focus_pm, 1000);
        let blocked = score_shot(&c, &[near], &sc, &w, &|_, _| false);
        assert_eq!(blocked.subjects_visible, 0);
        assert!(blocked.score < a.score);
        assert!((settings_ev_milli(110, 250, 100) - 14_885).abs() < 20);
    }

    #[test]
    fn the_instant_pays_more_timing_than_the_stage() {
        let w = Weights::embedded();
        let cam = Camera {
            pos: [0, 0, 165],
            focal_mm: 35,
            focus_cm: 500,
            aperture_x10: 80,
            shutter_denom: 250,
            iso: 100,
            shake_pm: 1000,
            ..Default::default()
        };
        let sc = Scene {
            moment_pm: 300,
            ..scene(false)
        };
        let calm = Capsule {
            base: [500, 0, 0],
            ..subject()
        };
        let apex = Capsule { apex: true, ..calm };
        let a = score_shot(&cam, &[calm], &sc, &w, &|_, _| true);
        let b = score_shot(&cam, &[apex], &sc, &w, &|_, _| true);
        assert_eq!((a.timing_pm, b.timing_pm), (300, 1000));
        assert!(b.score > a.score, "{a:?} {b:?}");
    }

    fn subject() -> Capsule {
        Capsule {
            id: 1,
            base: [1000, 0, 0],
            radius_cm: 25,
            height_cm: 180,
            yaw_md: 180_000,
            weight_pm: 1000,
            has_face: true,
            apex: false,
            ..Default::default()
        }
    }

    fn scene(action: bool) -> Scene {
        Scene {
            moment_pm: 1000,
            scene_ev_milli: 15_000,
            action,
            apex_moment_pm: 1000,
        }
    }

    #[test]
    fn weights_embedded_match_v0_defaults() {
        let w = Weights::embedded();
        assert_eq!(
            (w.subject, w.face, w.timing, w.focus, w.blur, w.exposure, w.horizon),
            (30, 10, 25, 15, 8, 7, 5)
        );
        assert_eq!(w.los_samples_pm, vec![900, 600, 300]);
        assert_eq!(w.shake_pm.get(1), 700);
        assert!(Weights::from_json("{}").is_err());
    }

    #[test]
    fn roll_tilts_the_horizon_and_the_basis() {
        let w = Weights::embedded();
        let mut c = cam();
        let level = score_shot(&c, &[subject()], &scene(false), &w, &|_, _| true);
        assert_eq!(level.horizon_pm, 1000);
        c.roll_md = 1000;
        assert_eq!(
            score_shot(&c, &[subject()], &scene(false), &w, &|_, _| true).horizon_pm,
            1000,
            "a degree of roll goes unnoticed"
        );
        c.roll_md = -10_000;
        let tilted = score_shot(&c, &[subject()], &scene(false), &w, &|_, _| true);
        assert!(
            tilted.horizon_pm < 800 && tilted.score < level.score,
            "{tilted:?}"
        );
        c.roll_md = 60_000;
        let dutch = score_shot(&c, &[subject()], &scene(false), &w, &|_, _| true);
        assert_eq!(dutch.horizon_pm, w.roll.floor);
        // 90 degrees of roll swaps right and up.
        let b = basis(0, 0, 90_000);
        assert_eq!(to_cam(&b, [0, 0, 0], [1000, 0, 100]), [-100, 0, 1000]);
        assert_eq!(to_cam(&b, [0, 0, 0], [1000, 100, 0]), [0, 100, 1000]);
        // Pitch and roll multiply.
        c.pitch_md = -45_000;
        c.roll_md = 60_000;
        let both = score_shot(&c, &[], &scene(false), &w, &|_, _| true);
        assert_eq!(both.horizon_pm, w.pitch.eval(45_000) * w.roll.floor / 1000);
    }

    #[test]
    fn blur_is_penalty_when_calm_and_bonus_in_action() {
        let w = Weights::embedded();
        let c = Camera {
            shutter_denom: 125,
            ..cam()
        };
        // Running across the frame at 3 m/s, 10 m away, 1/125 s: 120 um of smear (4 sharp limits).
        let runner = Capsule {
            vel_cm_s: [0, 300],
            ..subject()
        };
        let calm = score_shot(&c, &[runner], &scene(false), &w, &|_, _| true);
        let chaos = score_shot(&c, &[runner], &scene(true), &w, &|_, _| true);
        assert!(calm.blur_pm < 300, "{calm:?}");
        assert!(chaos.blur_pm > 1000, "{chaos:?}");
        assert!(chaos.blur_pm <= 1000 + w.bonus_cap_pm);
        assert!(chaos.score > calm.score);
        // A sharp frame in an action stage gets no motion bonus.
        let still = score_shot(&c, &[subject()], &scene(true), &w, &|_, _| true);
        assert!(still.blur_pm <= 1000 && still.blur_pm < chaos.blur_pm);
        // Way past the tolerance the figure stops reading even in chaos.
        let blur_out = Capsule {
            vel_cm_s: [0, 4000],
            ..subject()
        };
        let smear = score_shot(&c, &[blur_out], &scene(true), &w, &|_, _| true);
        assert!(smear.blur_pm < chaos.blur_pm, "{smear:?}");
    }

    #[test]
    fn panning_with_the_subject_sharpens_it_and_earns_the_pan_bonus() {
        let w = Weights::embedded();
        let runner = Capsule {
            vel_cm_s: [0, 300],
            ..subject()
        };
        // Braced (no handheld shake) so only the swing and the runner move.
        let still_cam = Camera {
            shutter_denom: 30,
            shake_pm: 0,
            ..cam()
        };
        // 3 m/s at 10 m = 0.3 rad/s = ~17189 md/s.
        let panning = Camera {
            yaw_rate_md_s: 17_189,
            ..still_cam
        };
        let wrong_way = Camera {
            yaw_rate_md_s: -17_189,
            ..still_cam
        };
        let a = score_shot(&still_cam, &[runner], &scene(false), &w, &|_, _| true);
        let p = score_shot(&panning, &[runner], &scene(false), &w, &|_, _| true);
        let x = score_shot(&wrong_way, &[runner], &scene(false), &w, &|_, _| true);
        assert!(a.blur_pm < 200, "{a:?}");
        assert_eq!(p.blur_pm, 1000 + w.pan_bonus_pm, "{p:?}");
        assert!(x.blur_pm < a.blur_pm, "{x:?}");
        // Swinging past a standing subject smears it.
        let swing = score_shot(&panning, &[subject()], &scene(false), &w, &|_, _| true);
        assert!(swing.blur_pm < 200, "{swing:?}");
    }

    /// The smear the renderer draws (ShotResult.shake_um) is the one the blur term used, with and without a subject.
    #[test]
    fn shake_smear_is_reported_exactly() {
        let w = Weights::embedded();
        for (focal, den, pm) in [(35, 15, 1000), (50, 30, 700), (85, 500, 400)] {
            let c = Camera {
                focal_mm: focal,
                shutter_denom: den,
                shake_pm: pm,
                ..cam()
            };
            let want = (w.shake_um as i64 * focal as i64 * pm as i64 / 1000 / den as i64) as i32;
            assert_eq!(
                score_shot(&c, &[], &scene(false), &w, &|_, _| true).shake_um,
                want
            );
        }
    }
}

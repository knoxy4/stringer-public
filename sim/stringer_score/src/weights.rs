//! Scorer weights from data/scoring/weights.json. Every leaf is `{value, _doc}`; only `value` is read.

use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct V<T> {
    value: T,
    #[serde(rename = "_doc")]
    _doc: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Mix {
    #[serde(default)]
    _doc: Option<serde::de::IgnoredAny>,
    subject: V<i32>,
    face: V<i32>,
    timing: V<i32>,
    focus: V<i32>,
    blur: V<i32>,
    exposure: V<i32>,
    horizon: V<i32>,
    proximity: V<i32>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Prox {
    #[serde(default)]
    _doc: Option<serde::de::IgnoredAny>,
    near_cm: V<i32>,
    far_cm: V<i32>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Gate {
    #[serde(default)]
    _doc: Option<serde::de::IgnoredAny>,
    floor_pm: V<i32>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Subj {
    full_size_frame_pm: V<i32>,
    secondary_share_pm: V<i32>,
    los_samples_pm: V<Vec<i32>>,
    focus_point_pm: V<i32>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Focus {
    coc_um: V<i32>,
}

#[derive(Deserialize, Clone, Copy, Debug, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct ByPosture {
    pub stand: i32,
    pub crouch: i32,
    pub prone: i32,
}

impl ByPosture {
    pub fn get(&self, posture: u8) -> i32 {
        match posture {
            0 => self.stand,
            1 => self.crouch,
            _ => self.prone,
        }
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Blur {
    sharp_limit_um: V<i32>,
    shake_um: V<i32>,
    shake_pm: V<ByPosture>,
    action_stages: V<Vec<String>>,
    action_tolerance_limits: V<i32>,
    action_bonus_pm_per_limit: V<i32>,
    pan_min_background_limits: V<i32>,
    pan_bonus_pm: V<i32>,
    bonus_cap_pm: V<i32>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Expo {
    pm_lost_per_ev: V<i32>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Horizon {
    pitch_free_md: V<i32>,
    pitch_span_md: V<i32>,
    pitch_drop_pm: V<i32>,
    pitch_floor_pm: V<i32>,
    roll_free_md: V<i32>,
    roll_span_md: V<i32>,
    roll_drop_pm: V<i32>,
    roll_floor_pm: V<i32>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct File {
    #[serde(default, rename = "note")]
    _note: Option<serde::de::IgnoredAny>,
    version: u32,
    mix: Mix,
    proximity: Prox,
    gate: Gate,
    subject: Subj,
    focus: Focus,
    blur: Blur,
    exposure: Expo,
    horizon: Horizon,
}

/// Ramp: full credit up to `free`, then lose `drop` per-mille over `span`, never below `floor`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Ramp {
    pub free: i32,
    pub span: i32,
    pub drop: i32,
    pub floor: i32,
}

impl Ramp {
    pub fn eval(&self, abs: i32) -> i32 {
        if abs <= self.free {
            1000
        } else {
            (1000 - (abs - self.free) * self.drop / self.span.max(1)).max(self.floor)
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Weights {
    pub subject: i32,
    pub face: i32,
    pub timing: i32,
    pub focus: i32,
    pub blur: i32,
    pub exposure: i32,
    pub horizon: i32,
    pub proximity: i32,
    /// Distance to the main subject, cm: full closeness credit at `near` or closer, none at `far` or further.
    pub prox_near_cm: i32,
    pub prox_far_cm: i32,
    pub gate_floor_pm: i32,
    pub full_size_frame_pm: i32,
    pub secondary_share_pm: i32,
    pub los_samples_pm: Vec<i32>,
    pub focus_point_pm: i32,
    pub coc_um: i32,
    pub sharp_limit_um: i32,
    pub shake_um: i32,
    pub shake_pm: ByPosture,
    /// Stage ids; the sim resolves them to indices.
    pub action_stages: Vec<String>,
    pub action_tolerance_limits: i32,
    pub action_bonus_pm_per_limit: i32,
    pub pan_min_background_limits: i32,
    pub pan_bonus_pm: i32,
    pub bonus_cap_pm: i32,
    pub ev_pm_lost: i32,
    pub pitch: Ramp,
    pub roll: Ramp,
}

pub const EMBEDDED_JSON: &str = include_str!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/../../data/scoring/weights.json"
));

impl Weights {
    pub fn from_json(s: &str) -> Result<Weights, String> {
        let f: File = serde_json::from_str(s).map_err(|e| format!("weights: {e}"))?;
        if f.version != 1 {
            return Err(format!("weights: unsupported version {}", f.version));
        }
        if f.subject.los_samples_pm.value.is_empty() {
            return Err("weights: subject.los_samples_pm is empty".into());
        }
        let w = Weights {
            subject: f.mix.subject.value,
            face: f.mix.face.value,
            timing: f.mix.timing.value,
            focus: f.mix.focus.value,
            blur: f.mix.blur.value,
            exposure: f.mix.exposure.value,
            horizon: f.mix.horizon.value,
            proximity: f.mix.proximity.value,
            prox_near_cm: f.proximity.near_cm.value,
            prox_far_cm: f.proximity.far_cm.value.max(f.proximity.near_cm.value + 1),
            gate_floor_pm: f.gate.floor_pm.value,
            full_size_frame_pm: f.subject.full_size_frame_pm.value.max(1),
            secondary_share_pm: f.subject.secondary_share_pm.value,
            los_samples_pm: f.subject.los_samples_pm.value,
            focus_point_pm: f.subject.focus_point_pm.value,
            coc_um: f.focus.coc_um.value.max(1),
            sharp_limit_um: f.blur.sharp_limit_um.value.max(1),
            shake_um: f.blur.shake_um.value,
            shake_pm: f.blur.shake_pm.value,
            action_stages: f.blur.action_stages.value,
            action_tolerance_limits: f.blur.action_tolerance_limits.value,
            action_bonus_pm_per_limit: f.blur.action_bonus_pm_per_limit.value,
            pan_min_background_limits: f.blur.pan_min_background_limits.value,
            pan_bonus_pm: f.blur.pan_bonus_pm.value,
            bonus_cap_pm: f.blur.bonus_cap_pm.value,
            ev_pm_lost: f.exposure.pm_lost_per_ev.value,
            pitch: Ramp {
                free: f.horizon.pitch_free_md.value,
                span: f.horizon.pitch_span_md.value,
                drop: f.horizon.pitch_drop_pm.value,
                floor: f.horizon.pitch_floor_pm.value,
            },
            roll: Ramp {
                free: f.horizon.roll_free_md.value,
                span: f.horizon.roll_span_md.value,
                drop: f.horizon.roll_drop_pm.value,
                floor: f.horizon.roll_floor_pm.value,
            },
        };
        Ok(w)
    }

    /// The repo's data/scoring/weights.json, compiled in.
    pub fn embedded() -> Weights {
        Weights::from_json(EMBEDDED_JSON).expect("embedded weights must parse")
    }
}

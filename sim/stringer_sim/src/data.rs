//! Data files (serde). Parsing only; no file I/O here. `Bundle::embedded()` compiles the repo's data in.

use serde::de::IgnoredAny;
use serde::Deserialize;
use std::collections::BTreeMap;

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct NamedRect {
    pub name: String,
    pub rect_cm: [i32; 4],
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct BuildingData {
    pub id: u8,
    pub name: String,
    pub rect_cm: [i32; 4],
    pub height_cm: i32,
    pub floors: u8,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct LevelData {
    pub id: u8,
    pub name: String,
    pub building: u8,
    pub z_cm: i32,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct LinkData {
    pub a: u8,
    pub b: u8,
    pub kind: String,
    pub a_pos: [i32; 2],
    pub b_pos: [i32; 2],
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct MapData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub name: String,
    pub cell_cm: i32,
    pub size_cells: [i32; 2],
    pub parapet_cm: i32,
    pub buildings: Vec<BuildingData>,
    #[serde(default)]
    pub streets: Vec<NamedRect>,
    #[serde(default)]
    pub courtyards: Vec<NamedRect>,
    /// Read by ue/Scripts/build_block01.py (asphalt patch); the sim doesn't use it.
    #[serde(default)]
    pub intersection: Option<NamedRect>,
    pub levels: Vec<LevelData>,
    pub links: Vec<LinkData>,
    pub zones: BTreeMap<String, [i32; 2]>,
    /// Things standing in the street that people walk round (D55): circles on the ground level.
    #[serde(default)]
    pub props: Vec<PropData>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct PropData {
    pub name: String,
    pub pos: [i32; 2],
    pub radius_cm: i32,
}

#[derive(Deserialize, Clone, Copy, Debug, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum Act {
    Hold,
    Goto,
    Wander,
    Flee,
    Fire,
    Hidden,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(untagged)]
pub enum Trans {
    One(String),
    Weighted(Vec<(String, u32)>),
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct StateData {
    #[serde(rename = "do")]
    pub act: Act,
    /// Entering this state is an instant worth catching (H3).
    #[serde(default)]
    pub apex: bool,
    pub anim: String,
    #[serde(default)]
    pub zone: Option<String>,
    #[serde(default)]
    pub face: Option<String>,
    #[serde(default)]
    pub exits: Vec<String>,
    #[serde(default)]
    pub spread_cm: i32,
    #[serde(default)]
    pub radius_cm: i32,
    #[serde(default)]
    pub speed_cm_s: i32,
    #[serde(default)]
    pub weight_pm: i32,
    #[serde(default)]
    pub burst_pm_per_s: i32,
    #[serde(default)]
    pub arrive: Option<Trans>,
    #[serde(default)]
    pub after_s: Option<u32>,
    #[serde(default)]
    pub next: Option<Trans>,
    #[serde(default)]
    pub on: BTreeMap<String, Trans>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct GroupData {
    pub name: String,
    pub count: u8,
    pub spawn: String,
    pub spawn_spread_cm: i32,
    pub initial: String,
    #[serde(default)]
    pub armed: bool,
    #[serde(default)]
    pub detainee: bool,
    #[serde(default)]
    pub vehicle: bool,
    pub states: BTreeMap<String, StateData>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct FactionData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub faction: String,
    pub faction_id: u8,
    pub groups: Vec<GroupData>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct StageData {
    pub id: String,
    pub t_s: u32,
    pub jitter_pm: i32,
    pub moment_pm: i32,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct DetentionData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub good_frame_note: Option<IgnoredAny>,
    pub stage: String,
    pub window_s: u32,
    pub window_moment_pm: i32,
    pub good_frame_zone_cm: i32,
    pub sites: Vec<String>,
}

#[derive(Deserialize, Clone, Copy, Debug)]
#[serde(deny_unknown_fields)]
pub struct PostureVals {
    pub stand: i32,
    pub crouch: i32,
    pub prone: i32,
}

impl PostureVals {
    pub fn get(&self, posture: u8) -> i32 {
        match posture {
            0 => self.stand,
            1 => self.crouch,
            _ => self.prone,
        }
    }
}

/// Militia attention outside the detention window: a shorter range and a share of the gain.
#[derive(Deserialize, Clone, Copy, Debug)]
#[serde(deny_unknown_fields)]
pub struct NearData {
    pub range_cm: i32,
    pub gain_scale_pm: i32,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct DetectionData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub range_cm: i32,
    pub near: NearData,
    pub fov_md: i32,
    pub gain_pm_per_s: PostureVals,
    pub decay_pm_per_s: i32,
    pub search_s: u32,
}

#[derive(Deserialize, Clone, Copy, Debug)]
#[serde(deny_unknown_fields)]
pub struct HideData {
    pub bag: u32,
    pub boot: u32,
    pub decoy: u32,
}

impl HideData {
    pub fn get(&self, spot: u8) -> u32 {
        match spot {
            0 => self.bag,
            1 => self.boot,
            _ => self.decoy,
        }
    }
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct StrayData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub range_cm: i32,
    pub hit_pm_per_burst: PostureVals,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct FailData {
    pub detection: DetectionData,
    pub hide_confiscate_pm: HideData,
    pub stray_fire: StrayData,
}

#[derive(Deserialize, Clone, Copy, Debug)]
#[serde(deny_unknown_fields)]
pub struct AvoidData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub personal_cm: i32,
    pub push_cm_s: i32,
    pub arrive_slack_cm: i32,
    /// How far from a vehicle's centre people are kept (D55). 0 = they walk through it, as before.
    #[serde(default)]
    pub vehicle_cm: i32,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct EventsData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub day: String,
    pub duration_s: u32,
    pub scene_ev_milli: i32,
    pub pre_moment_pm: i32,
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub apex_note: Option<IgnoredAny>,
    pub apex_ticks: u32,
    pub apex_moment_pm: i32,
    pub jitter_s: i32,
    pub stages: Vec<StageData>,
    pub detention: DetentionData,
    pub avoidance: AvoidData,
    pub fail: FailData,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct CueData {
    pub id: String,
    pub kind: String,
    pub stage: String,
    pub lead_s: u32,
    #[serde(default)]
    pub lead_jitter_s: u32,
    #[serde(default)]
    pub lines: Vec<String>,
    #[serde(default)]
    pub lines_by_site: BTreeMap<String, Vec<String>>,
    /// Per drawn site: replaces lead_s (D15: the courtyard is called earlier).
    #[serde(default)]
    pub lead_s_by_site: BTreeMap<String, u32>,
}

fn default_lead_range() -> [u32; 2] {
    [30, 90]
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct CuesData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub variants: u8,
    /// Allowed cue lead before its stage, seconds [min, max]; jittered leads are clamped to it.
    #[serde(default = "default_lead_range")]
    pub lead_range_s: [u32; 2],
    pub cues: Vec<CueData>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct AnimData {
    pub name: String,
    pub height_cm: i32,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct AnimsData {
    /// Authoring note: accepted, never stored.
    #[serde(default)]
    pub note: Option<IgnoredAny>,
    pub anims: Vec<AnimData>,
}

#[derive(Clone, Debug)]
pub struct Bundle {
    pub map: MapData,
    /// Sorted by faction_id.
    pub factions: Vec<FactionData>,
    pub events: EventsData,
    pub cues: CuesData,
    pub anims: AnimsData,
    /// data/scoring/weights.json (L1).
    pub weights: stringer_score::Weights,
}

fn parse<T: for<'a> Deserialize<'a>>(what: &str, s: &str) -> Result<T, String> {
    serde_json::from_str(s).map_err(|e| format!("{what}: {e}"))
}

impl Bundle {
    pub fn from_strs(
        map: &str,
        factions: &[&str],
        events: &str,
        cues: &str,
        anims: &str,
        weights: &str,
    ) -> Result<Bundle, String> {
        let mut f: Vec<FactionData> = factions
            .iter()
            .enumerate()
            .map(|(i, s)| parse(&format!("faction[{i}]"), s))
            .collect::<Result<_, _>>()?;
        f.sort_by_key(|x| x.faction_id);
        Ok(Bundle {
            map: parse("map", map)?,
            factions: f,
            events: parse("events", events)?,
            cues: parse("cues", cues)?,
            anims: parse("anims", anims)?,
            weights: stringer_score::Weights::from_json(weights)?,
        })
    }

    pub fn embedded() -> Bundle {
        macro_rules! d {
            ($p:literal) => {
                include_str!(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/", $p))
            };
        }
        Bundle::from_strs(
            d!("map/block01.grid.json"),
            &[
                d!("factions/army.json"),
                d!("factions/militia.json"),
                d!("factions/crowd.json"),
                d!("factions/medics.json"),
                d!("factions/vehicles.json"),
            ],
            d!("events/day01.json"),
            d!("cues/day01.json"),
            d!("anims/manifest.json"),
            stringer_score::weights::EMBEDDED_JSON,
        )
        .expect("embedded data must parse")
    }
}

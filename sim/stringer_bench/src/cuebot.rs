//! Cuebot: a player model for the G2 readability baseline. It only sees a `PlayerView` (the map, its own body,
//! the cue lines heard so far, and agents in line of sight); it never touches `Sim` or the schedule.
//! The bench (the scorer) is the only side that knows the drawn site.

use crate::{run, RunResult};
use std::collections::BTreeMap;
use stringer_core::score::fx::{atan2_md, len2, len3};
use stringer_core::world::{Eye, World};
use stringer_core::*;

/// How far the player can make out what someone is doing.
pub const SIGHT_CM: i64 = 8000;
/// Cuebot stops this close (horizontal) to where it expects the detention, once it has a clear view.
pub const STOP_CM: i64 = 1000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Seen {
    pub id: u16,
    pub faction: u8,
    /// Visible traits only: AGENT_DETAINEE (hands up / escorted family), AGENT_ARMED, AGENT_VEHICLE.
    pub flags: u8,
    pub x: i32,
    pub y: i32,
    pub vx: i32,
    pub vy: i32,
}

/// Everything a player has on this tick.
pub struct PlayerView<'a> {
    pub tick: u32,
    pub world: &'a World,
    pub level: u8,
    pub pos: [i32; 2],
    pub eye: [i32; 3],
    /// Cue line heard this tick (radio / crowd murmur / engine), as authored in cues/<day>.json.
    pub heard: Option<&'a str>,
    pub visible: Vec<Seen>,
}

/// Line id for a StepOut cue (cue_id 1-based, cue_arg into the flattened line list). Same table the DLL serves
/// through stringer_cue_line, so the bot and the game hear the same line.
pub fn cue_line(b: &Bundle, cue_id: u16, cue_arg: u16) -> Option<&str> {
    let c = b.cues.cues.get(cue_id.checked_sub(1)? as usize)?;
    if c.lines_by_site.is_empty() {
        return c.lines.get(cue_arg as usize).map(|s| s.as_str());
    }
    let nv = b.cues.variants.max(1) as u16;
    let site = b.events.detention.sites.get((cue_arg / nv) as usize)?;
    c.lines_by_site
        .get(site)?
        .get((cue_arg % nv) as usize)
        .map(|s| s.as_str())
}

/// Builds the player's view. Agents count as seen with a line of sight from the eye to their chest.
pub fn view<'a>(b: &'a Bundle, sim: &'a Sim, out: &StepOut) -> PlayerView<'a> {
    let w = sim.world();
    let p = sim.player();
    let eye_p = sim.player_eye_pos();
    let eye = w.eye_on(p.level, eye_p);
    let mut poses = vec![AgentPose::default(); sim.agents().len()];
    sim.poses(&mut poses);
    let visible = poses
        .iter()
        .filter(|a| a.flags & AGENT_ACTIVE != 0)
        .filter(|a| {
            let h = b
                .anims
                .anims
                .get(a.anim as usize)
                .map_or(170, |x| x.height_cm);
            let chest = [a.x, a.y, h * 6 / 10];
            len3(
                (chest[0] - eye_p[0]) as i64,
                (chest[1] - eye_p[1]) as i64,
                (chest[2] - eye_p[2]) as i64,
            ) <= SIGHT_CM
                && w.los(
                    eye,
                    Eye {
                        p: chest,
                        inside: 0,
                        roof: 0,
                    },
                )
        })
        .map(|a| Seen {
            id: a.id,
            faction: a.faction,
            flags: a.flags & (AGENT_DETAINEE | AGENT_ARMED | AGENT_VEHICLE),
            x: a.x,
            y: a.y,
            vx: a.vx_cm_s as i32,
            vy: a.vy_cm_s as i32,
        })
        .collect();
    PlayerView {
        tick: sim.tick(),
        world: w,
        level: p.level,
        pos: [p.x, p.y],
        eye: eye_p,
        heard: if out.cue_id != 0 {
            cue_line(b, out.cue_id, out.cue_arg)
        } else {
            None
        },
        visible,
    }
}

pub struct Cuebot {
    /// Line -> the place it names (what the radio actually says), from cues lines_by_site.
    names: BTreeMap<String, String>,
    /// The places detentions are known to happen (the map's site_* labels a returning player knows).
    places: Vec<(String, [i32; 2])>,
    /// Ablation switch: false = ignore the site-naming radio lines, read only crowd flow.
    pub use_radio: bool,
    pub heard: Vec<(u32, String)>,
    pub guess: Option<(String, [i32; 2], u32)>,
    watch: [i32; 2],
    drift_heard: bool,
    flow: [i64; 2],
    flow_at: [i64; 2],
    flow_n: i64,
    target: Option<[i32; 2]>,
    path: Vec<[i32; 2]>,
    pi: usize,
    stuck: u32,
    last: [i32; 2],
    settled: bool,
    pressed: bool,
    last_shot: u32,
}

impl Cuebot {
    pub fn new(b: &Bundle, use_radio: bool) -> Result<Cuebot, String> {
        let mut names = BTreeMap::new();
        let mut places = BTreeMap::new();
        let zones = &b.map.zones;
        for c in &b.cues.cues {
            for (place, lines) in &c.lines_by_site {
                let pos = *zones
                    .get(place)
                    .ok_or(format!("cuebot: place {place} not on the map"))?;
                places.insert(place.clone(), pos);
                for l in lines {
                    names.insert(l.clone(), place.clone());
                }
            }
        }
        let watch = *zones
            .get("checkpoint")
            .ok_or("cuebot: map has no checkpoint (the main intersection)")?;
        Ok(Cuebot {
            names,
            places: places.into_iter().collect(),
            use_radio,
            heard: Vec::new(),
            guess: None,
            watch,
            drift_heard: false,
            flow: [0, 0],
            flow_at: [0, 0],
            flow_n: 0,
            target: None,
            path: Vec::new(),
            pi: 0,
            stuck: 0,
            last: [0, 0],
            settled: false,
            pressed: false,
            last_shot: 0,
        })
    }

    fn set_guess(&mut self, place: &str, t: u32) {
        if self.guess.as_ref().is_some_and(|g| g.0 == place) {
            return;
        }
        let pos = self.places.iter().find(|p| p.0 == place).map(|p| p.1);
        if let Some(pos) = pos {
            self.guess = Some((place.to_string(), pos, t));
            self.target = None;
            self.settled = false;
        }
    }

    /// Crowd-flow read: people drifting the same way point at the place. Pick the known place best lined up
    /// with the mean flow from where the movers are.
    fn read_flow(&mut self, v: &PlayerView) {
        if !self.drift_heard {
            return;
        }
        for s in &v.visible {
            if s.faction == 0 || s.flags & AGENT_VEHICLE != 0 || (s.vx == 0 && s.vy == 0) {
                continue;
            }
            self.flow[0] += s.vx as i64;
            self.flow[1] += s.vy as i64;
            self.flow_at[0] += s.x as i64;
            self.flow_at[1] += s.y as i64;
            self.flow_n += 1;
        }
        if self.flow_n < 90 || v.tick % 30 != 0 {
            return;
        }
        let at = [self.flow_at[0] / self.flow_n, self.flow_at[1] / self.flow_n];
        let dir = atan2_md(self.flow[1], self.flow[0]);
        let best = self
            .places
            .iter()
            .map(|(n, p)| {
                let to = atan2_md(p[1] as i64 - at[1], p[0] as i64 - at[0]);
                let mut d = (to - dir).rem_euclid(360_000);
                if d > 180_000 {
                    d = 360_000 - d;
                }
                (d, n.clone())
            })
            .min();
        if let Some((d, n)) = best {
            if d <= 45_000 {
                self.set_guess(&n, v.tick);
            }
        }
    }

    fn walk(&mut self, v: &PlayerView, f: &mut InputFrame) -> bool {
        let Some(t) = self.target else { return true };
        if self.path.is_empty() {
            self.path = v.world.path(v.pos, t);
            self.pi = 0;
        }
        while self.pi < self.path.len() {
            let w = self.path[self.pi];
            let (dx, dy) = ((w[0] - v.pos[0]) as i64, (w[1] - v.pos[1]) as i64);
            if len2(dx, dy) <= 20 || self.stuck > 90 {
                self.pi += 1;
                self.stuck = 0;
                continue;
            }
            f.yaw_md = atan2_md(dy, dx);
            f.move_y = 1000;
            self.stuck = if v.pos == self.last {
                self.stuck + 1
            } else {
                0
            };
            return false;
        }
        true
    }

    fn view_of(&self, v: &PlayerView, p: [i32; 2]) -> bool {
        v.world.los(
            v.world.eye_on(v.level, v.eye),
            Eye {
                p: [p[0], p[1], 120],
                inside: 0,
                roof: 0,
            },
        )
    }

    pub fn frame(&mut self, v: &PlayerView) -> InputFrame {
        let mut f = InputFrame::idle(v.tick);
        f.hide_spot = HIDE_BOOT;
        if let Some(line) = v.heard {
            self.heard.push((v.tick, line.to_string()));
            if line.starts_with("flow_toward") {
                self.drift_heard = true;
            }
            if self.use_radio {
                if let Some(place) = self.names.get(line).cloned() {
                    self.set_guess(&place, v.tick);
                }
            }
        }
        if !self.use_radio || self.guess.is_none() {
            self.read_flow(v);
        }
        let goal = self.guess.as_ref().map_or(self.watch, |g| g.1);
        let near = if self.guess.is_some() { STOP_CM } else { 1500 };
        if self.target.is_none() {
            self.target = Some(goal);
            self.path.clear();
        }
        let (dx, dy) = ((goal[0] - v.pos[0]) as i64, (goal[1] - v.pos[1]) as i64);
        if !self.settled && len2(dx, dy) <= near && self.view_of(v, goal) {
            self.settled = true;
        }
        if !self.settled && !self.walk(v, &mut f) {
            self.last = v.pos;
            return f;
        }
        self.settled = true;
        self.last = v.pos;
        // Settled: frame the expected place; shoot when the detainees are there and still.
        let (dz, d) = ((120 - v.eye[2]) as i64, len2(dx, dy));
        f.yaw_md = atan2_md(dy, dx);
        f.pitch_md = atan2_md(dz, d);
        f.focal_mm = 85;
        f.focus_cm = len3(dx, dy, dz).max(100) as i32;
        let held = v
            .visible
            .iter()
            .filter(|s| s.flags & AGENT_DETAINEE != 0 && s.vx == 0 && s.vy == 0)
            .filter(|s| len2((s.x - goal[0]) as i64, (s.y - goal[1]) as i64) <= 600)
            .count();
        let gap = if held >= 2 { 30 } else { 600 };
        if self.pressed {
            self.pressed = false;
        } else if self.guess.is_some() && v.tick.saturating_sub(self.last_shot) >= gap {
            f.shutter_press = 1;
            self.pressed = true;
            self.last_shot = v.tick;
        }
        f
    }
}

pub fn cuebot_run(
    bundle: &Bundle,
    seed: u64,
    use_radio: bool,
    max_ticks: u32,
    timeline: Option<&mut dyn std::io::Write>,
) -> Result<(RunResult, Cuebot), String> {
    let mut sim = Sim::new(bundle, seed)?;
    let mut bot = Cuebot::new(bundle, use_radio)?;
    let r = run(
        &mut sim,
        seed,
        max_ticks,
        |s, o| Some(bot.frame(&view(bundle, s, o))),
        timeline,
    )?;
    Ok((r, bot))
}

/// Where a driver stood at T-60 s before the detention window, scored against the good-frame zone.
#[derive(Clone, Debug)]
pub struct Probe {
    pub seed: u64,
    pub site: String,
    pub tick: u32,
    pub level: u8,
    pub pos: [i32; 2],
    pub dist_cm: i64,
    pub in_zone: bool,
    pub guess: Option<String>,
    pub guess_tick: Option<u32>,
}

/// G2 prompt tick: 60 s before the detention window opens (the sim owns it; the game's prompt uses the same tick).
pub fn g2_tick(sim: &Sim) -> u32 {
    sim.g2_tick()
}

fn probe_of(sim: &Sim, seed: u64) -> Probe {
    let p = sim.player();
    let s = sim.schedule();
    Probe {
        seed,
        site: s.site_name.clone(),
        tick: sim.tick(),
        level: p.level,
        pos: [p.x, p.y],
        dist_cm: len2((p.x - s.site_pos[0]) as i64, (p.y - s.site_pos[1]) as i64),
        in_zone: sim.in_good_frame_zone(p.level, p.x, p.y),
        guess: None,
        guess_tick: None,
    }
}

pub fn cuebot_probe(bundle: &Bundle, seed: u64, use_radio: bool) -> Result<Probe, String> {
    let mut sim = Sim::new(bundle, seed)?;
    let t = g2_tick(&sim);
    let mut bot = Cuebot::new(bundle, use_radio)?;
    run(
        &mut sim,
        seed,
        t,
        |s, o| Some(bot.frame(&view(bundle, s, o))),
        None,
    )?;
    let mut pr = probe_of(&sim, seed);
    pr.guess = bot.guess.as_ref().map(|g| g.0.clone());
    pr.guess_tick = bot.guess.as_ref().map(|g| g.2);
    Ok(pr)
}

pub fn oracle_probe(bundle: &Bundle, seed: u64) -> Result<Probe, String> {
    let mut sim = Sim::new(bundle, seed)?;
    let t = g2_tick(&sim);
    let mut bot = crate::Oracle::default();
    run(&mut sim, seed, t, |s, _| Some(bot.frame(s)), None)?;
    Ok(probe_of(&sim, seed))
}

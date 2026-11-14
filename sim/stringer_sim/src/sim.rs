//! The tick: event chain, cues, agents, player, fail rules, shots, hash.

use crate::abi::*;
use crate::data::{Act, Bundle, EventsData, Trans};
use crate::rng::{SplitMix64, Streams};
use crate::world::{Eye, World};
use std::collections::{BTreeMap, VecDeque};
use stringer_score::fx::{atan2_md, cos_md, len2, len3, sin_md};
use stringer_score::{score_shot, Camera, Capsule, Scene, Weights};

const LINK_RADIUS_CM: i64 = 150;
const EXTRACT_RADIUS_CM: i64 = 300;
const PLAYER_SPEED: [i64; 3] = [400, 150, 50];
const EYE_CM: [i32; 3] = [165, 100, 30];

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum Ev {
    Stage(u8),
    Cue(u8),
    WindowEnd,
}

#[derive(Clone, Copy, Debug)]
enum ZoneRef {
    At([i32; 2]),
    Site,
}

type TransRt = Vec<(u8, u32)>;

#[derive(Clone, Debug)]
struct StateRt {
    act: Act,
    apex: bool,
    anim: u16,
    zone: Option<ZoneRef>,
    face: Option<ZoneRef>,
    exits: Vec<[i32; 2]>,
    spread: i32,
    radius: i32,
    speed: i32,
    weight: i32,
    burst_ppm_tick: u32,
    arrive: Option<TransRt>,
    after_ticks: Option<u32>,
    next: Option<TransRt>,
    on: BTreeMap<Ev, TransRt>,
}

#[derive(Clone, Debug)]
struct GroupRt {
    faction: u8,
    states: Vec<StateRt>,
    initial: u8,
    flags: u8,
    spawn: [i32; 2],
    spread: i32,
    count: u8,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Agent {
    pub id: u16,
    pub faction: u8,
    pub group: u8,
    pub state: u8,
    pub x: i32,
    pub y: i32,
    pub yaw_md: i32,
    pub vx: i32,
    pub vy: i32,
    pub flags: u8,
    rem: i32,
    path: Vec<[i32; 2]>,
    path_i: u16,
    timer: u32,
    wait: u32,
    /// The tick this agent's instant ends (H3); in apex while the sim's tick is below it.
    apex_until: u32,
}

#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct Player {
    pub level: u8,
    pub x: i32,
    pub y: i32,
    pub yaw_md: i32,
    pub pitch_md: i32,
    pub roll_md: i32,
    /// Yaw on the previous tick; the difference is the camera's swing rate.
    pub prev_yaw_md: i32,
    pub posture: u8,
    pub hide: u8,
    pub frames_left: u8,
    pub film_lost: bool,
    pub search_ticks: u32,
    pub detained: bool,
    pub confiscated: bool,
    pub hit: bool,
    pub extracted: bool,
    rem_x: i32,
    rem_y: i32,
    prev_press: u8,
    prev_floor: u8,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Schedule {
    pub site: u8,
    pub site_name: String,
    pub site_pos: [i32; 2],
    pub jitter_s: i32,
    pub stage_ids: Vec<String>,
    pub stage_ticks: Vec<u32>,
    pub window: (u32, u32),
    pub cue_ids: Vec<String>,
    pub cue_ticks: Vec<u32>,
    pub cue_args: Vec<u16>,
    pub end_tick: u32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum StepError {
    TickMismatch { expected: u32, got: u32 },
}

pub struct Sim {
    world: World,
    groups: Vec<GroupRt>,
    anim_h: Vec<i32>,
    ev: EventsData,
    moments: Vec<i32>,
    weights: Weights,
    /// Per stage index: subject blur reads as action (weights blur.action_stages).
    action_stage: Vec<bool>,
    sched: Schedule,
    rng: Streams,
    tick: u32,
    agents: Vec<Agent>,
    player: Player,
    detection: u32,
    shots: Vec<ShotResult>,
    cue_queue: VecDeque<(u16, u16)>,
    day_over: bool,
    last_shot: u32,
    hash: u64,
    /// G2 mode: raise OUT_G2_PROMPT at T-60 s. Presentation only, never hashed.
    g2_prompt: bool,
    /// Per cue (index = cue_id - 1): kind and its flattened line ids, same order as StepOut.cue_arg. Not hashed.
    cue_lines: Vec<(String, Vec<String>)>,
}

struct Fnv(u64);
impl Fnv {
    fn u64(&mut self, v: u64) {
        for b in v.to_le_bytes() {
            self.0 ^= b as u64;
            self.0 = self.0.wrapping_mul(0x0000_0100_0000_01b3);
        }
    }
    fn i(&mut self, v: i32) {
        self.u64(v as u32 as u64);
    }
}

fn norm_md(a: i32) -> i32 {
    let a = a.rem_euclid(360_000);
    if a > 180_000 {
        a - 360_000
    } else {
        a
    }
}

fn pick(t: &TransRt, rng: &mut SplitMix64) -> u8 {
    if t.len() == 1 {
        return t[0].0;
    }
    let total: u32 = t.iter().map(|x| x.1).sum();
    let mut r = rng.below(total.max(1));
    for &(s, w) in t {
        if r < w {
            return s;
        }
        r -= w;
    }
    t[t.len() - 1].0
}

impl Sim {
    pub fn new(b: &Bundle, seed: u64) -> Result<Sim, String> {
        let world = World::from_data(&b.map)?;
        let ev = b.events.clone();
        let anim_names: Vec<&str> = b.anims.anims.iter().map(|a| a.name.as_str()).collect();
        let anim_h: Vec<i32> = b.anims.anims.iter().map(|a| a.height_cm).collect();
        let stage_ix = |id: &str| ev.stages.iter().position(|s| s.id == id);
        let cue_ix = |id: &str| b.cues.cues.iter().position(|c| c.id == id);
        let sites: Vec<[i32; 2]> = ev
            .detention
            .sites
            .iter()
            .map(|s| {
                world
                    .zones
                    .get(s)
                    .copied()
                    .ok_or(format!("events: site {s} not a zone"))
            })
            .collect::<Result<_, _>>()?;
        if sites.is_empty() {
            return Err("events: no detention sites".into());
        }
        let det_stage = stage_ix(&ev.detention.stage).ok_or("events: detention stage missing")?;
        // Per-seed draws. Draw order is part of the determinism contract.
        let mut rng = Streams::new(seed);
        let jitter_s = rng.events.range(-ev.jitter_s, ev.jitter_s);
        let site = rng.events.below(sites.len() as u32) as u8;
        let site_name = ev.detention.sites[site as usize].clone();

        // Compile faction state machines.
        let zone = |z: &str| -> Result<ZoneRef, String> {
            if z == "$site" {
                Ok(ZoneRef::Site)
            } else {
                world
                    .zones
                    .get(z)
                    .map(|p| ZoneRef::At(*p))
                    .ok_or(format!("unknown zone {z}"))
            }
        };
        let mut groups = Vec::new();
        for f in &b.factions {
            for g in &f.groups {
                let names: Vec<&String> = g.states.keys().collect();
                let six = |n: &str| {
                    names
                        .iter()
                        .position(|x| *x == n)
                        .map(|i| i as u8)
                        .ok_or(format!("{}/{}: unknown state {n}", f.faction, g.name))
                };
                let tr = |t: &Trans| -> Result<TransRt, String> {
                    match t {
                        Trans::One(s) => Ok(vec![(six(s)?, 1)]),
                        Trans::Weighted(v) if !v.is_empty() => {
                            v.iter().map(|(s, w)| Ok((six(s)?, *w))).collect()
                        }
                        Trans::Weighted(_) => Err("empty weighted transition".into()),
                    }
                };
                let mut states = Vec::new();
                for (sn, s) in &g.states {
                    let ctx = |e: String| format!("{}/{}/{}: {e}", f.faction, g.name, sn);
                    let anim = anim_names
                        .iter()
                        .position(|a| *a == s.anim)
                        .ok_or_else(|| ctx(format!("unknown anim {}", s.anim)))?
                        as u16;
                    let mut on = BTreeMap::new();
                    // "<event>@<site>" applies only when that site is drawn and overrides "<event>".
                    let mut keyed: Vec<(&str, &Trans)> = Vec::new();
                    for (k, t) in &s.on {
                        match k.split_once('@') {
                            Some((_, st)) if !ev.detention.sites.iter().any(|x| x == st) => {
                                return Err(ctx(format!("unknown site in {k}")));
                            }
                            Some((e, st)) if *st == site_name => keyed.push((e, t)),
                            Some(_) => {}
                            None if s.on.contains_key(&format!("{k}@{site_name}")) => {}
                            None => keyed.push((k.as_str(), t)),
                        }
                    }
                    for (k, t) in keyed {
                        let key = if let Some(id) = k.strip_prefix("stage:") {
                            Ev::Stage(
                                stage_ix(id).ok_or_else(|| ctx(format!("unknown stage {id}")))?
                                    as u8,
                            )
                        } else if let Some(id) = k.strip_prefix("cue:") {
                            Ev::Cue(
                                cue_ix(id).ok_or_else(|| ctx(format!("unknown cue {id}")))? as u8
                            )
                        } else if k == "window_end" {
                            Ev::WindowEnd
                        } else {
                            return Err(ctx(format!("unknown event {k}")));
                        };
                        on.insert(key, tr(t).map_err(ctx)?);
                    }
                    if matches!(s.act, Act::Goto | Act::Wander) && s.zone.is_none() {
                        return Err(ctx("goto/wander needs zone".into()));
                    }
                    if s.act == Act::Flee && s.exits.is_empty() {
                        return Err(ctx("flee needs exits".into()));
                    }
                    states.push(StateRt {
                        act: s.act,
                        apex: s.apex,
                        anim,
                        zone: s.zone.as_deref().map(zone).transpose().map_err(ctx)?,
                        face: s.face.as_deref().map(zone).transpose().map_err(ctx)?,
                        exits: s
                            .exits
                            .iter()
                            .map(|e| match zone(e) {
                                Ok(ZoneRef::At(p)) => Ok(p),
                                _ => Err(ctx(format!("bad exit {e}"))),
                            })
                            .collect::<Result<_, _>>()?,
                        spread: s.spread_cm,
                        radius: s.radius_cm,
                        speed: s.speed_cm_s,
                        weight: s.weight_pm,
                        burst_ppm_tick: (s.burst_pm_per_s.max(0) as u32) * 1000 / TICK_HZ,
                        arrive: s.arrive.as_ref().map(tr).transpose().map_err(ctx)?,
                        after_ticks: s.after_s.map(|x| x * TICK_HZ),
                        next: s.next.as_ref().map(tr).transpose().map_err(ctx)?,
                        on,
                    });
                }
                let ZoneRef::At(spawn) = zone(&g.spawn)? else {
                    return Err("spawn cannot be $site".into());
                };
                let mut flags = 0;
                if g.armed {
                    flags |= AGENT_ARMED;
                }
                if g.detainee {
                    flags |= AGENT_DETAINEE;
                }
                if g.vehicle {
                    flags |= AGENT_VEHICLE;
                }
                groups.push(GroupRt {
                    faction: f.faction_id,
                    states,
                    initial: six(&g.initial)?,
                    flags,
                    spawn,
                    spread: g.spawn_spread_cm,
                    count: g.count,
                });
            }
        }
        let n_agents: usize = groups.iter().map(|g| g.count as usize).sum();
        if n_agents > MAX_AGENTS || groups.len() > 255 {
            return Err(format!("too many agents: {n_agents} > {MAX_AGENTS}"));
        }

        // Per-seed schedule.
        let stage_ticks: Vec<u32> = ev
            .stages
            .iter()
            .map(|s| {
                (s.t_s as i64 * TICK_HZ as i64
                    + jitter_s as i64 * TICK_HZ as i64 * s.jitter_pm as i64 / 1000)
                    .max(1) as u32
            })
            .collect();
        if stage_ticks.windows(2).any(|w| w[0] >= w[1]) {
            return Err("events: stages out of order after jitter".into());
        }
        let window = (
            stage_ticks[det_stage],
            stage_ticks[det_stage] + ev.detention.window_s * TICK_HZ,
        );
        let nv = b.cues.variants.max(1);
        let (mut cue_ticks, mut cue_args) = (Vec::new(), Vec::new());
        for c in &b.cues.cues {
            let si = stage_ix(&c.stage).ok_or(format!("cue {}: unknown stage", c.id))?;
            let [lo, hi] = b.cues.lead_range_s;
            if lo > hi {
                return Err("cues: lead_range_s min > max".into());
            }
            let base = c
                .lead_s_by_site
                .get(&site_name)
                .copied()
                .unwrap_or(c.lead_s);
            if let Some(k) = c
                .lead_s_by_site
                .keys()
                .find(|k| !ev.detention.sites.contains(k))
            {
                return Err(format!("cue {}: lead_s_by_site: unknown site {k}", c.id));
            }
            if [c.lead_s]
                .iter()
                .chain(c.lead_s_by_site.values())
                .any(|l| *l < lo || *l > hi)
            {
                return Err(format!("cue {}: lead_s must be {lo}..{hi}", c.id));
            }
            if c.lines_by_site.is_empty() {
                if c.lines.len() != nv as usize {
                    return Err(format!("cue {}: need {nv} lines", c.id));
                }
            } else if ev.detention.sites.iter().any(|s| {
                c.lines_by_site
                    .get(s)
                    .is_none_or(|l| l.len() != nv as usize)
            }) {
                return Err(format!(
                    "cue {}: lines_by_site needs {nv} lines per site",
                    c.id
                ));
            }
            let v = rng.cues.below(nv as u32) as u16;
            let j = c.lead_jitter_s as i32;
            let lead = (base as i32 + rng.cues.range(-j, j)).clamp(lo as i32, hi as i32) as u32;
            cue_ticks.push(stage_ticks[si].saturating_sub(lead * TICK_HZ));
            cue_args.push(if c.lines_by_site.is_empty() {
                v
            } else {
                site as u16 * nv as u16 + v
            });
        }
        let sched = Schedule {
            site,
            site_name,
            site_pos: sites[site as usize],
            jitter_s,
            stage_ids: ev.stages.iter().map(|s| s.id.clone()).collect(),
            stage_ticks,
            window,
            cue_ids: b.cues.cues.iter().map(|c| c.id.clone()).collect(),
            cue_ticks,
            cue_args,
            end_tick: ev.duration_s * TICK_HZ,
        };
        let safe = *world
            .zones
            .get("safehouse")
            .ok_or("map: zone safehouse missing")?;
        let moments = ev.stages.iter().map(|s| s.moment_pm).collect();
        let mut action_stage = vec![false; ev.stages.len()];
        for id in &b.weights.action_stages {
            let k =
                stage_ix(id).ok_or(format!("weights: blur.action_stages: unknown stage {id}"))?;
            action_stage[k] = true;
        }
        let mut sim = Sim {
            world,
            groups,
            anim_h,
            ev,
            moments,
            weights: b.weights.clone(),
            action_stage,
            sched,
            rng,
            tick: 0,
            agents: Vec::new(),
            player: Player {
                x: safe[0],
                y: safe[1],
                frames_left: ROLL_FRAMES,
                ..Default::default()
            },
            detection: 0,
            shots: Vec::new(),
            cue_queue: VecDeque::new(),
            day_over: false,
            last_shot: NO_SHOT,
            hash: 0,
            g2_prompt: false,
            cue_lines: b
                .cues
                .cues
                .iter()
                .map(|c| {
                    let flat = if c.lines_by_site.is_empty() {
                        c.lines.clone()
                    } else {
                        b.events
                            .detention
                            .sites
                            .iter()
                            .flat_map(|site| c.lines_by_site[site].iter().cloned())
                            .collect()
                    };
                    (c.kind.clone(), flat)
                })
                .collect(),
        };
        for gi in 0..sim.groups.len() {
            let g = &sim.groups[gi];
            let (spawn, spread, count, faction, initial, flags) =
                (g.spawn, g.spread, g.count, g.faction, g.initial, g.flags);
            for _ in 0..count {
                let p = sim.scatter(spawn, spread, true);
                let id = sim.agents.len() as u16;
                sim.agents.push(Agent {
                    id,
                    faction,
                    group: gi as u8,
                    state: 0,
                    x: p[0],
                    y: p[1],
                    yaw_md: 0,
                    vx: 0,
                    vy: 0,
                    flags,
                    rem: 0,
                    path: Vec::new(),
                    path_i: 0,
                    timer: 0,
                    wait: 0,
                    apex_until: 0,
                });
                sim.enter(id as usize, initial);
            }
        }
        sim.hash = sim.compute_hash();
        Ok(sim)
    }

    /// Random walkable point within ±spread of c (spawn or ai stream).
    fn scatter(&mut self, c: [i32; 2], spread: i32, spawn: bool) -> [i32; 2] {
        for _ in 0..8 {
            let r = if spawn {
                &mut self.rng.spawn
            } else {
                &mut self.rng.ai
            };
            let p = [
                c[0] + r.range(-spread, spread),
                c[1] + r.range(-spread, spread),
            ];
            if self.world.walkable(0, p[0], p[1]) {
                return p;
            }
        }
        c
    }

    fn resolve(&self, z: ZoneRef) -> [i32; 2] {
        match z {
            ZoneRef::At(p) => p,
            ZoneRef::Site => self.sched.site_pos,
        }
    }

    fn st(&self, i: usize) -> &StateRt {
        let a = &self.agents[i];
        &self.groups[a.group as usize].states[a.state as usize]
    }

    fn enter(&mut self, i: usize, s: u8) {
        {
            let a = &mut self.agents[i];
            a.state = s;
            a.timer = 0;
            a.wait = 0;
            a.path.clear();
            a.path_i = 0;
        }
        let st = self.st(i).clone();
        if st.apex {
            self.agents[i].apex_until = self.tick + self.ev.apex_ticks;
        }
        if st.act == Act::Hidden {
            self.agents[i].flags &= !AGENT_ACTIVE;
        } else {
            self.agents[i].flags |= AGENT_ACTIVE;
        }
        let from = [self.agents[i].x, self.agents[i].y];
        let target = match st.act {
            Act::Goto => {
                let c = self.resolve(st.zone.unwrap_or(ZoneRef::At(from)));
                Some(self.scatter(c, st.spread, false))
            }
            Act::Flee => st
                .exits
                .iter()
                .min_by_key(|e| {
                    let (dx, dy) = ((e[0] - from[0]) as i64, (e[1] - from[1]) as i64);
                    dx * dx + dy * dy
                })
                .copied(),
            _ => None,
        };
        if let Some(t) = target {
            self.agents[i].path = self.world.path(from, t);
        }
    }

    fn transition(&mut self, i: usize, t: &TransRt) {
        let s = pick(t, &mut self.rng.ai);
        self.enter(i, s);
    }

    /// Moves along the path; returns true when the path is exhausted.
    fn advance(&mut self, i: usize, speed: i32) -> bool {
        // Within the arrive slack of a waypoint, move on if the next leg is a clear straight walk.
        let slack = self.ev.avoidance.arrive_slack_cm as i64;
        let (pi, n) = (self.agents[i].path_i as usize, self.agents[i].path.len());
        if speed > 0 && slack > 0 && pi < n {
            let a = &self.agents[i];
            let t = a.path[pi];
            if len2((t[0] - a.x) as i64, (t[1] - a.y) as i64) <= slack
                && (pi + 1 == n || self.world.clear_line([a.x, a.y], a.path[pi + 1]))
            {
                self.agents[i].path_i += 1;
            } else if a.flags & AGENT_VEHICLE == 0 {
                // A waypoint under a sandbag wall or a parked truck can't be stood on: touching the thing is arriving.
                let reach = self.ev.avoidance.personal_cm as i64 + slack;
                let hit = self.obstacles().iter().any(|o| {
                    len2((t[0] - o[0]) as i64, (t[1] - o[1]) as i64) < o[2] as i64
                        && len2((a.x - o[0]) as i64, (a.y - o[1]) as i64) <= o[2] as i64 + reach
                });
                if hit {
                    self.agents[i].path_i += 1;
                }
            }
        }
        let a = &mut self.agents[i];
        let (ox, oy) = (a.x, a.y);
        if (a.path_i as usize) < a.path.len() {
            let t = a.path[a.path_i as usize];
            let (dx, dy) = ((t[0] - a.x) as i64, (t[1] - a.y) as i64);
            let dist = len2(dx, dy);
            let budget = speed + a.rem;
            let s = (budget / TICK_HZ as i32) as i64;
            a.rem = budget % TICK_HZ as i32;
            if s >= dist {
                a.x = t[0];
                a.y = t[1];
                a.path_i += 1;
            } else if dist > 0 {
                let (mx, my) = ((dx * s / dist) as i32, (dy * s / dist) as i32);
                // Shoved off the path line by separation: slide along a wall rather than into it.
                let w = &self.world;
                (a.x, a.y) = if w.walkable(0, a.x + mx, a.y + my) {
                    (a.x + mx, a.y + my)
                } else if w.walkable(0, a.x + mx, a.y) {
                    (a.x + mx, a.y)
                } else if w.walkable(0, a.x, a.y + my) {
                    (a.x, a.y + my)
                } else {
                    (a.x + mx, a.y + my)
                };
            }
        }
        a.vx = (a.x - ox) * TICK_HZ as i32;
        a.vy = (a.y - oy) * TICK_HZ as i32;
        if a.vx != 0 || a.vy != 0 {
            a.yaw_md = atan2_md(a.vy as i64, a.vx as i64);
        }
        a.path_i as usize >= a.path.len()
    }

    fn face(&mut self, i: usize, z: Option<ZoneRef>) {
        if let Some(z) = z {
            let p = self.resolve(z);
            let a = &mut self.agents[i];
            let (dx, dy) = ((p[0] - a.x) as i64, (p[1] - a.y) as i64);
            if dx.abs() + dy.abs() > 10 {
                a.yaw_md = atan2_md(dy, dx);
            }
        }
    }

    fn update_agent(&mut self, i: usize) {
        self.agents[i].flags &= !AGENT_FIRING;
        self.agents[i].timer += 1;
        if self.agents[i].flags & AGENT_ACTIVE == 0 {
            self.agents[i].vx = 0;
            self.agents[i].vy = 0;
            return;
        }
        let st = self.st(i).clone();
        if let (Some(after), Some(next)) = (st.after_ticks, st.next.as_ref()) {
            if self.agents[i].timer >= after {
                return self.transition(i, next);
            }
        }
        match st.act {
            Act::Goto | Act::Flee => {
                if self.advance(i, st.speed) {
                    if let Some(t) = st.arrive.as_ref() {
                        self.transition(i, t);
                    }
                }
            }
            Act::Wander => {
                if self.advance(i, st.speed) {
                    if self.agents[i].wait > 0 {
                        self.agents[i].wait -= 1;
                    } else {
                        let here = [self.agents[i].x, self.agents[i].y];
                        let c = self.resolve(st.zone.unwrap_or(ZoneRef::At(here)));
                        let mut tgt = here;
                        for _ in 0..4 {
                            let p = [
                                c[0] + self.rng.crowd.range(-st.radius, st.radius),
                                c[1] + self.rng.crowd.range(-st.radius, st.radius),
                            ];
                            if self.world.walkable(0, p[0], p[1]) {
                                tgt = p;
                                break;
                            }
                        }
                        let a = &self.agents[i];
                        let path = self.world.path([a.x, a.y], tgt);
                        let wait = self.rng.crowd.range(60, 180) as u32;
                        let a = &mut self.agents[i];
                        a.path = path;
                        a.path_i = 0;
                        a.wait = wait;
                    }
                }
            }
            Act::Fire => {
                self.advance(i, 0);
                self.face(i, st.face);
                if self.rng.gunfire.chance_ppm(st.burst_ppm_tick) {
                    self.agents[i].flags |= AGENT_FIRING;
                }
            }
            Act::Hold => {
                self.advance(i, 0);
                self.face(i, st.face);
            }
            Act::Hidden => {}
        }
    }

    /// What people walk round this tick: the map's props, then each active vehicle, as [x, y, radius_cm].
    fn obstacles(&self) -> Vec<[i32; 3]> {
        let mut out = self.world.props.clone();
        let r = self.ev.avoidance.vehicle_cm;
        if r > 0 {
            for a in &self.agents {
                if a.flags & AGENT_ACTIVE != 0 && a.flags & AGENT_VEHICLE != 0 {
                    out.push([a.x, a.y, r]);
                }
            }
        }
        out
    }

    /// Person-to-person separation. Displacements are computed from this tick's positions for every
    /// pair in index order, then applied together, so the result doesn't depend on update order.
    fn separate(&mut self) {
        let av = self.ev.avoidance;
        let min = 2 * av.personal_cm as i64;
        if min <= 0 {
            return;
        }
        let cap = (av.push_cm_s / TICK_HZ as i32).max(1) as i64;
        let n = self.agents.len();
        let person = |a: &Agent| a.flags & AGENT_ACTIVE != 0 && a.flags & AGENT_VEHICLE == 0;
        let moving = |a: &Agent| (a.path_i as usize) < a.path.len();
        let mut push = vec![[0i64; 2]; n];
        for i in 0..n {
            let a = &self.agents[i];
            if !person(a) {
                continue;
            }
            for j in i + 1..n {
                let b = &self.agents[j];
                if !person(b) {
                    continue;
                }
                let (dx, dy) = ((b.x - a.x) as i64, (b.y - a.y) as i64);
                if dx.abs() >= min || dy.abs() >= min {
                    continue;
                }
                let d = len2(dx, dy);
                if d >= min {
                    continue;
                }
                // Unit vector a -> b, per-mille; exact overlap splits along +X by index.
                let (ux, uy) = if d == 0 {
                    (1000, 0)
                } else {
                    (dx * 1000 / d, dy * 1000 / d)
                };
                let over = min - d;
                let (sa, sb) = match (moving(a), moving(b)) {
                    (true, false) => (0, 1000),
                    (false, true) => (1000, 0),
                    _ => (500, 500),
                };
                // Two walkers also sidestep to their own right, so head-on pairs pass instead of tunnelling.
                let side = if moving(a) && moving(b) { 500 } else { 0 };
                push[i][0] += (-ux * sa + uy * side) * over / 1_000_000;
                push[i][1] += (-uy * sa - ux * side) * over / 1_000_000;
                push[j][0] += (ux * sb - uy * side) * over / 1_000_000;
                push[j][1] += (uy * sb + ux * side) * over / 1_000_000;
            }
        }
        // Things that don't give way (D55): a person inside one's circle is pushed straight out of it, and a walker
        // also to his own right, so he goes round instead of leaning on it.
        let obstacles = self.obstacles();
        if !obstacles.is_empty() {
            let personal = av.personal_cm as i64;
            for (i, p) in push.iter_mut().enumerate() {
                let a = &self.agents[i];
                if !person(a) {
                    continue;
                }
                for o in &obstacles {
                    let keep = o[2] as i64 + personal;
                    let (dx, dy) = ((a.x - o[0]) as i64, (a.y - o[1]) as i64);
                    if dx.abs() >= keep || dy.abs() >= keep {
                        continue;
                    }
                    let d = len2(dx, dy);
                    if d >= keep {
                        continue;
                    }
                    let (ux, uy) = if d == 0 {
                        (1000, 0)
                    } else {
                        (dx * 1000 / d, dy * 1000 / d)
                    };
                    let over = keep - d;
                    let side = if moving(a) { 700 } else { 0 };
                    p[0] += (ux * 1000 + uy * side) * over / 1_000_000;
                    p[1] += (uy * 1000 - ux * side) * over / 1_000_000;
                }
            }
        }
        for (i, p) in push.iter().enumerate() {
            let (mut px, mut py) = (p[0], p[1]);
            if px == 0 && py == 0 {
                continue;
            }
            let m = len2(px, py);
            if m > cap {
                px = px * cap / m;
                py = py * cap / m;
            }
            let a = &self.agents[i];
            let (x, y) = (a.x, a.y);
            let (px, py) = (px as i32, py as i32);
            let w = &self.world;
            let to = if w.walkable(0, x + px, y + py) {
                (x + px, y + py)
            } else if w.walkable(0, x + px, y) {
                (x + px, y)
            } else if w.walkable(0, x, y + py) {
                (x, y + py)
            } else {
                (x, y)
            };
            let a = &mut self.agents[i];
            (a.x, a.y) = to;
        }
    }

    fn dispatch(&mut self, e: Ev) {
        for i in 0..self.agents.len() {
            if let Some(t) = self.st(i).on.get(&e).cloned() {
                self.transition(i, &t);
            }
        }
    }

    pub fn stage_at(&self, t: u32) -> u8 {
        self.sched.stage_ticks.iter().filter(|&&s| s <= t).count() as u8
    }

    fn in_window(&self) -> bool {
        self.tick >= self.sched.window.0 && self.tick < self.sched.window.1
    }

    fn player_eye(&self) -> Eye {
        let p = &self.player;
        let z = self.world.levels[p.level as usize].z_cm + EYE_CM[p.posture as usize];
        self.world.eye_on(p.level, [p.x, p.y, z])
    }

    fn agent_eye(&self, a: &Agent) -> Eye {
        Eye {
            p: [
                a.x,
                a.y,
                self.anim_h[self.st(a.id as usize).anim as usize] - 15,
            ],
            inside: 0,
            roof: 0,
        }
    }

    fn update_player(&mut self, inp: &InputFrame) {
        let p = &mut self.player;
        p.hide = inp.hide_spot.min(HIDE_DECOY);
        p.prev_yaw_md = p.yaw_md;
        p.yaw_md = norm_md(inp.yaw_md);
        p.roll_md = inp.roll_md.clamp(-90_000, 90_000);
        p.pitch_md = inp.pitch_md.clamp(-89_000, 89_000);
        if p.search_ticks > 0 {
            p.search_ticks -= 1;
            p.prev_floor = inp.floor_action;
            return;
        }
        p.posture = inp.posture.min(POSTURE_PRONE);
        let (mut mx, mut my) = (
            inp.move_x.clamp(-1000, 1000) as i64,
            inp.move_y.clamp(-1000, 1000) as i64,
        );
        let m = len2(mx, my);
        if m > 1000 {
            mx = mx * 1000 / m;
            my = my * 1000 / m;
        }
        let (s, c) = (sin_md(p.yaw_md) as i64, cos_md(p.yaw_md) as i64);
        let spd = PLAYER_SPEED[p.posture as usize];
        let vx = spd * (my * c - mx * s) / (1000 * 65536);
        let vy = spd * (my * s + mx * c) / (1000 * 65536);
        let bx = vx as i32 + p.rem_x;
        let by = vy as i32 + p.rem_y;
        let (dx, dy) = (bx.div_euclid(TICK_HZ as i32), by.div_euclid(TICK_HZ as i32));
        p.rem_x = bx.rem_euclid(TICK_HZ as i32);
        p.rem_y = by.rem_euclid(TICK_HZ as i32);
        let (x, y, lv) = (p.x, p.y, p.level);
        let w = &self.world;
        let (nx, ny) = if w.walkable(lv, x + dx, y + dy) {
            (x + dx, y + dy)
        } else if w.walkable(lv, x + dx, y) {
            (x + dx, y)
        } else if w.walkable(lv, x, y + dy) {
            (x, y + dy)
        } else {
            (x, y)
        };
        let p = &mut self.player;
        p.x = nx;
        p.y = ny;
        let fa = inp.floor_action;
        if fa != 0 && fa != p.prev_floor {
            let near = |q: [i32; 2]| len2((q[0] - p.x) as i64, (q[1] - p.y) as i64);
            match fa {
                FLOOR_UP => {
                    if let Some(l) = self
                        .world
                        .links
                        .iter()
                        .find(|l| l.a == p.level && near(l.a_pos) <= LINK_RADIUS_CM)
                    {
                        (p.level, p.x, p.y) = (l.b, l.b_pos[0], l.b_pos[1]);
                    }
                }
                FLOOR_DOWN => {
                    if let Some(l) = self
                        .world
                        .links
                        .iter()
                        .find(|l| l.b == p.level && near(l.b_pos) <= LINK_RADIUS_CM)
                    {
                        (p.level, p.x, p.y) = (l.a, l.a_pos[0], l.a_pos[1]);
                    }
                }
                FLOOR_EXTRACT => {
                    let safe = self.world.zones["safehouse"];
                    if p.level == 0 && near(safe) <= EXTRACT_RADIUS_CM {
                        p.extracted = true;
                    }
                }
                _ => {}
            }
        }
        p.prev_floor = fa;
    }

    fn lose_film(&mut self) {
        self.player.film_lost = true;
        self.player.frames_left = 0;
        for s in &mut self.shots {
            s.flags |= SHOT_LOST;
        }
    }

    fn fail_rules(&mut self, flags: &mut u32) {
        let pe = self.player_eye();
        let posture = self.player.posture;
        let det = self.ev.fail.detection.clone();
        let mut gain: u32 = 0;
        // In the window they watch the whole street. The rest of the day they only mind someone close.
        let (range, scale) = if self.in_window() {
            (det.range_cm as i64, 1000)
        } else {
            (det.near.range_cm as i64, det.near.gain_scale_pm as i64)
        };
        if self.player.search_ticks == 0 && !self.player.detained {
            for a in self
                .agents
                .iter()
                .filter(|a| a.faction == 1 && a.flags & AGENT_ACTIVE != 0)
            {
                let ae = self.agent_eye(a);
                let d = len3(
                    (pe.p[0] - ae.p[0]) as i64,
                    (pe.p[1] - ae.p[1]) as i64,
                    (pe.p[2] - ae.p[2]) as i64,
                );
                if d >= range {
                    continue;
                }
                let to = atan2_md((pe.p[1] - ae.p[1]) as i64, (pe.p[0] - ae.p[0]) as i64);
                if norm_md(to - a.yaw_md).abs() > det.fov_md / 2 || !self.world.los(ae, pe) {
                    continue;
                }
                let falloff = 1000 - 750 * d / range.max(1);
                gain += (det.gain_pm_per_s.get(posture) as i64 * falloff * scale
                    / 1000
                    / TICK_HZ as i64) as u32;
            }
        }
        if gain > 0 {
            self.detection = (self.detection + gain).min(1_000_000);
        } else {
            self.detection = self
                .detection
                .saturating_sub(det.decay_pm_per_s as u32 * 1000 / TICK_HZ);
        }
        if self.detection >= 1_000_000 {
            self.detection = 0;
            self.player.detained = true;
            self.player.search_ticks = det.search_s * TICK_HZ;
            *flags |= OUT_DETAINED_NOW;
            let pm = self.ev.fail.hide_confiscate_pm.get(self.player.hide);
            if !self.player.film_lost && self.rng.fail.chance_ppm(pm * 1000) {
                self.player.confiscated = true;
                self.lose_film();
            }
        }
        let sf = self.ev.fail.stray_fire.clone();
        for i in 0..self.agents.len() {
            if self.agents[i].flags & AGENT_FIRING == 0 {
                continue;
            }
            *flags |= OUT_GUNFIRE;
            if self.player.hit {
                continue;
            }
            let ae = self.agent_eye(&self.agents[i]);
            let d = len3(
                (pe.p[0] - ae.p[0]) as i64,
                (pe.p[1] - ae.p[1]) as i64,
                (pe.p[2] - ae.p[2]) as i64,
            );
            if d >= sf.range_cm as i64 || !self.world.los(ae, pe) {
                continue;
            }
            let ppm = sf.hit_pm_per_burst.get(posture) as i64 * 1000 * (sf.range_cm as i64 - d)
                / sf.range_cm as i64;
            if self.rng.fail.chance_ppm(ppm as u32) {
                self.player.hit = true;
                self.lose_film();
            }
        }
    }

    fn take_shot(&mut self, inp: &InputFrame) -> ShotResult {
        let p = &self.player;
        let pe = self.player_eye();
        let cam = Camera {
            pos: pe.p,
            yaw_md: p.yaw_md,
            pitch_md: p.pitch_md,
            roll_md: p.roll_md,
            yaw_rate_md_s: norm_md(p.yaw_md - p.prev_yaw_md) * TICK_HZ as i32,
            focal_mm: inp.focal_mm.clamp(20, 300),
            focus_cm: inp.focus_cm.clamp(30, 100_000),
            aperture_x10: inp.aperture_x10.clamp(10, 320),
            shutter_denom: inp.shutter_denom.clamp(1, 8000),
            iso: inp.iso.clamp(25, 6400),
            shake_pm: self.weights.shake_pm.get(p.posture),
        };
        let caps: Vec<Capsule> = self
            .agents
            .iter()
            .filter(|a| a.flags & AGENT_ACTIVE != 0)
            .map(|a| {
                let st = self.st(a.id as usize);
                let veh = a.flags & AGENT_VEHICLE != 0;
                Capsule {
                    id: a.id,
                    base: [a.x, a.y, 0],
                    radius_cm: if veh { 120 } else { 25 },
                    height_cm: self.anim_h[st.anim as usize],
                    vel_cm_s: [a.vx, a.vy],
                    yaw_md: a.yaw_md,
                    weight_pm: st.weight,
                    has_face: !veh,
                    apex: a.apex_until > self.tick,
                }
            })
            .collect();
        let stage = self.stage_at(self.tick);
        let moment = if self.in_window() {
            self.ev.detention.window_moment_pm
        } else if stage == 0 {
            self.ev.pre_moment_pm
        } else {
            self.moments[stage as usize - 1]
        };
        let w = &self.world;
        let los = |a: [i32; 3], b: [i32; 3]| {
            w.los(
                Eye { p: a, ..pe },
                Eye {
                    p: b,
                    inside: 0,
                    roof: 0,
                },
            )
        };
        let sc = score_shot(
            &cam,
            &caps,
            &Scene {
                moment_pm: moment,
                scene_ev_milli: self.ev.scene_ev_milli,
                action: stage > 0 && self.action_stage[stage as usize - 1],
                apex_moment_pm: self.ev.apex_moment_pm,
            },
            &self.weights,
            &los,
        );
        ShotResult {
            shot_id: self.shots.len() as u32,
            tick: self.tick,
            cam_x: cam.pos[0],
            cam_y: cam.pos[1],
            cam_z: cam.pos[2],
            yaw_md: cam.yaw_md,
            pitch_md: cam.pitch_md,
            focal_mm: cam.focal_mm,
            focus_cm: cam.focus_cm,
            aperture_x10: cam.aperture_x10,
            shutter_denom: cam.shutter_denom,
            iso: cam.iso,
            score: sc.score,
            subject_pm: sc.subject_pm,
            face_pm: sc.face_pm,
            timing_pm: sc.timing_pm,
            focus_pm: sc.focus_pm,
            blur_pm: sc.blur_pm,
            exposure_pm: sc.exposure_pm,
            horizon_pm: sc.horizon_pm,
            proximity_pm: sc.proximity_pm,
            subjects_visible: sc.subjects_visible,
            primary_agent: sc.primary.unwrap_or(u16::MAX),
            stage,
            level: p.level,
            flags: 0,
            posture: p.posture,
            shake_um: sc.shake_um,
            yaw_rate_md_s: cam.yaw_rate_md_s,
        }
    }

    pub fn step(&mut self, inp: &InputFrame) -> Result<StepOut, StepError> {
        if self.day_over {
            return Ok(self.out(OUT_DAY_OVER, (0, 0)));
        }
        if inp.tick != self.tick {
            return Err(StepError::TickMismatch {
                expected: self.tick,
                got: inp.tick,
            });
        }
        let mut flags = 0u32;
        let t = self.tick;
        for k in 0..self.sched.stage_ticks.len() {
            if self.sched.stage_ticks[k] == t {
                self.dispatch(Ev::Stage(k as u8));
            }
        }
        if self.sched.window.1 == t {
            self.dispatch(Ev::WindowEnd);
        }
        for k in 0..self.sched.cue_ticks.len() {
            if self.sched.cue_ticks[k] == t {
                self.cue_queue
                    .push_back((k as u16 + 1, self.sched.cue_args[k]));
                self.dispatch(Ev::Cue(k as u8));
            }
        }
        self.update_player(inp);
        for i in 0..self.agents.len() {
            self.update_agent(i);
        }
        self.separate();
        self.fail_rules(&mut flags);
        let press = inp.shutter_press != 0 && self.player.prev_press == 0;
        self.player.prev_press = inp.shutter_press;
        if press
            && self.player.frames_left > 0
            && !self.player.film_lost
            && self.player.search_ticks == 0
            && !self.player.hit
        {
            let s = self.take_shot(inp);
            self.last_shot = s.shot_id;
            self.shots.push(s);
            self.player.frames_left -= 1;
            flags |= OUT_SHOT_TAKEN;
        }
        if self.player.hit || self.player.extracted || t + 1 >= self.sched.end_tick {
            self.day_over = true;
        }
        self.tick += 1;
        self.hash = self.compute_hash();
        let cue = self.cue_queue.pop_front().unwrap_or((0, 0));
        Ok(self.out(flags, cue))
    }

    fn out(&self, mut flags: u32, cue: (u16, u16)) -> StepOut {
        let p = &self.player;
        let pe = self.player_eye();
        let set = |f: &mut u32, b: bool, bit: u32| {
            if b {
                *f |= bit
            }
        };
        set(&mut flags, p.search_ticks > 0, OUT_SEARCHING);
        set(&mut flags, p.hit, OUT_HIT);
        set(&mut flags, self.day_over, OUT_DAY_OVER);
        set(&mut flags, p.film_lost, OUT_FILM_LOST);
        set(
            &mut flags,
            self.tick > 0 && (self.sched.window.0..self.sched.window.1).contains(&(self.tick - 1)),
            OUT_WINDOW,
        );
        set(&mut flags, p.extracted, OUT_EXTRACTED);
        let (g2, last) = (self.g2_tick(), self.tick.saturating_sub(1));
        set(
            &mut flags,
            self.g2_prompt && self.tick > 0 && last >= g2 && last < g2 + G2_MARK_WINDOW_S * TICK_HZ,
            OUT_G2_PROMPT,
        );
        StepOut {
            hash: self.hash,
            tick: self.tick,
            flags,
            player_x: p.x,
            player_y: p.y,
            player_z: pe.p[2] - EYE_CM[p.posture as usize],
            player_yaw_md: p.yaw_md,
            player_pitch_md: p.pitch_md,
            detection_pm: self.detection / 1000,
            last_shot_id: self.last_shot,
            agent_count: self.agents.len() as u16,
            cue_id: cue.0,
            cue_arg: cue.1,
            stage: self.stage_at(self.tick.saturating_sub(1)),
            player_level: p.level,
            player_posture: p.posture,
            frames_left: p.frames_left,
            hide_spot: p.hide,
            reserved0: 0,
        }
    }

    fn compute_hash(&self) -> u64 {
        let mut h = Fnv(0xcbf2_9ce4_8422_2325);
        h.u64(self.tick as u64);
        for r in self.rng.all() {
            h.u64(r);
        }
        h.u64(self.sched.site as u64);
        for &t in self
            .sched
            .stage_ticks
            .iter()
            .chain(self.sched.cue_ticks.iter())
        {
            h.u64(t as u64);
        }
        let p = &self.player;
        for v in [
            p.level as i32,
            p.x,
            p.y,
            p.yaw_md,
            p.pitch_md,
            p.posture as i32,
            p.hide as i32,
            p.frames_left as i32,
            p.film_lost as i32,
            p.search_ticks as i32,
            p.detained as i32,
            p.confiscated as i32,
            p.hit as i32,
            p.extracted as i32,
            p.rem_x,
            p.rem_y,
            p.prev_press as i32,
            p.prev_floor as i32,
            p.roll_md,
            p.prev_yaw_md,
        ] {
            h.i(v);
        }
        h.u64(self.detection as u64);
        h.u64(self.day_over as u64);
        for a in &self.agents {
            for v in [
                a.id as i32,
                a.faction as i32,
                a.group as i32,
                a.state as i32,
                a.x,
                a.y,
                a.yaw_md,
                a.vx,
                a.vy,
                a.flags as i32,
                a.rem,
                a.path_i as i32,
                a.timer as i32,
                a.wait as i32,
                a.path.len() as i32,
            ] {
                h.i(v);
            }
            for w in &a.path {
                h.i(w[0]);
                h.i(w[1]);
            }
        }
        for s in &self.shots {
            for v in [
                s.shot_id as i32,
                s.tick as i32,
                s.cam_x,
                s.cam_y,
                s.cam_z,
                s.yaw_md,
                s.pitch_md,
                s.focal_mm,
                s.focus_cm,
                s.aperture_x10,
                s.shutter_denom,
                s.iso,
                s.score,
                s.subject_pm,
                s.face_pm,
                s.timing_pm,
                s.focus_pm,
                s.blur_pm,
                s.exposure_pm,
                s.horizon_pm,
                s.subjects_visible as i32,
                s.primary_agent as i32,
                s.stage as i32,
                s.level as i32,
                s.flags as i32,
                s.posture as i32,
            ] {
                h.i(v);
            }
        }
        for &(c, a) in &self.cue_queue {
            h.i(c as i32);
            h.i(a as i32);
        }
        h.0
    }

    pub fn hash(&self) -> u64 {
        self.hash
    }
    pub fn tick(&self) -> u32 {
        self.tick
    }
    pub fn day_over(&self) -> bool {
        self.day_over
    }
    pub fn schedule(&self) -> &Schedule {
        &self.sched
    }
    /// G2 prompt tick: 60 s before the detention window opens.
    pub fn g2_tick(&self) -> u32 {
        self.sched.window.0.saturating_sub(60 * TICK_HZ)
    }
    /// What a StepOut cue says: (kind, line id) for cue_id (1-based) and cue_arg (into the flattened lines).
    pub fn cue_line(&self, cue_id: u16, cue_arg: u16) -> Option<(&str, &str)> {
        let (kind, lines) = self.cue_lines.get(cue_id.checked_sub(1)? as usize)?;
        Some((kind.as_str(), lines.get(cue_arg as usize)?.as_str()))
    }
    /// G2 mode (config "g2": true) raises OUT_G2_PROMPT for G2_MARK_WINDOW_S from g2_tick. Doesn't touch the hash.
    pub fn set_g2_prompt(&mut self, on: bool) {
        self.g2_prompt = on;
    }
    pub fn player(&self) -> &Player {
        &self.player
    }
    pub fn world(&self) -> &World {
        &self.world
    }
    pub fn agents(&self) -> &[Agent] {
        &self.agents
    }
    pub fn shots(&self) -> &[ShotResult] {
        &self.shots
    }
    pub fn shot(&self, id: u32) -> Option<&ShotResult> {
        self.shots.get(id as usize)
    }
    /// How many people are at their instant right now (H3). Bench and tests.
    pub fn apex_count(&self) -> usize {
        self.agents
            .iter()
            .filter(|a| a.flags & AGENT_ACTIVE != 0 && a.apex_until > self.tick)
            .count()
    }

    pub fn detection_pm(&self) -> u32 {
        self.detection / 1000
    }
    pub fn player_eye_pos(&self) -> [i32; 3] {
        self.player_eye().p
    }

    /// Writes up to buf.len() poses; returns the total agent count.
    pub fn poses(&self, buf: &mut [AgentPose]) -> usize {
        for (a, o) in self.agents.iter().zip(buf.iter_mut()) {
            *o = AgentPose {
                id: a.id,
                faction: a.faction,
                group: a.group,
                x: a.x,
                y: a.y,
                z: 0,
                yaw_md: a.yaw_md,
                vx_cm_s: a.vx.clamp(i16::MIN as i32, i16::MAX as i32) as i16,
                vy_cm_s: a.vy.clamp(i16::MIN as i32, i16::MAX as i32) as i16,
                anim: self.st(a.id as usize).anim,
                state: a.state,
                flags: a.flags,
            };
        }
        self.agents.len()
    }

    /// G2 good-frame zone: within events detention.good_frame_zone_cm (horizontal) of the drawn site, with a
    /// standing-eye line of sight to the site at 120 cm. Scoring aid for the bench; players never see it.
    pub fn in_good_frame_zone(&self, level: u8, x: i32, y: i32) -> bool {
        let s = self.sched.site_pos;
        let r = self.ev.detention.good_frame_zone_cm as i64;
        if len2((x - s[0]) as i64, (y - s[1]) as i64) > r {
            return false;
        }
        let Some(lv) = self.world.levels.get(level as usize) else {
            return false;
        };
        let eye = self
            .world
            .eye_on(level, [x, y, lv.z_cm + EYE_CM[POSTURE_STAND as usize]]);
        self.world.los(
            eye,
            Eye {
                p: [s[0], s[1], 120],
                inside: 0,
                roof: 0,
            },
        )
    }

    /// Test/bench hook: place the player directly (bypasses movement). Not exposed over the ABI.
    #[doc(hidden)]
    pub fn debug_place_player(&mut self, level: u8, x: i32, y: i32) {
        self.player.level = level;
        self.player.x = x;
        self.player.y = y;
    }
}

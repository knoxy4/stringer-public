//! Headless harness: runs, input logs (run-length JSONL), replay, oracle + cuebot drivers, golden fixtures.

pub mod cuebot;
pub mod g2;

use serde_json::{json, Value};
use std::io::{BufRead, Write};
use stringer_core::score::fx::{atan2_md, len2};
use stringer_core::*;

pub struct RunResult {
    pub seed: u64,
    pub hashes: Vec<u64>,
    pub inputs: Vec<InputFrame>,
    pub shots: Vec<ShotResult>,
    pub final_hash: u64,
    pub ticks: u32,
    pub last_out: StepOut,
}

/// Steps until `next` returns None, the day ends, or max_ticks. `next` gets the sim and the previous StepOut
/// (default before the first tick).
pub fn run(
    sim: &mut Sim,
    seed: u64,
    max_ticks: u32,
    mut next: impl FnMut(&Sim, &StepOut) -> Option<InputFrame>,
    mut timeline: Option<&mut dyn Write>,
) -> Result<RunResult, String> {
    let mut r = RunResult {
        seed,
        hashes: Vec::new(),
        inputs: Vec::new(),
        shots: Vec::new(),
        final_hash: sim.hash(),
        ticks: 0,
        last_out: StepOut::default(),
    };
    while sim.tick() < max_ticks && !sim.day_over() {
        let Some(f) = next(sim, &r.last_out) else {
            break;
        };
        let out = sim.step(&f).map_err(|e| format!("{e:?}"))?;
        r.hashes.push(out.hash);
        r.inputs.push(f);
        if let Some(w) = timeline.as_mut() {
            let mut line = json!({"t": out.tick, "h": format!("{:016x}", out.hash), "stage": out.stage, "flags": out.flags,
                "p": [out.player_level, out.player_x, out.player_y, out.player_z]});
            if out.cue_id != 0 {
                line["cue"] = json!([out.cue_id, out.cue_arg]);
            }
            if out.flags & OUT_SHOT_TAKEN != 0 {
                let s = sim.shot(out.last_shot_id).unwrap();
                line["shot"] = json!([s.shot_id, s.score]);
            }
            if out.detection_pm > 0 {
                line["det"] = json!(out.detection_pm);
            }
            writeln!(w, "{line}").map_err(|e| e.to_string())?;
        }
        r.last_out = out;
    }
    r.shots = sim.shots().to_vec();
    r.final_hash = sim.hash();
    r.ticks = sim.tick();
    Ok(r)
}

fn frame_fields(f: &InputFrame) -> [i64; 14] {
    [
        f.move_x as i64,
        f.move_y as i64,
        f.yaw_md as i64,
        f.pitch_md as i64,
        f.focal_mm as i64,
        f.focus_cm as i64,
        f.aperture_x10 as i64,
        f.shutter_denom as i64,
        f.iso as i64,
        f.posture as i64,
        f.shutter_press as i64,
        f.floor_action as i64,
        f.hide_spot as i64,
        f.roll_md as i64,
    ]
}

fn frame_from(tick: u32, v: &[i64]) -> Result<InputFrame, String> {
    // 13 fields = ABI v1 log (no roll), 14 = v2.
    if v.len() != 13 && v.len() != 14 {
        return Err("input log: frame needs 13 (v1) or 14 (v2) fields".into());
    }
    let i = |k: usize| v[k] as i32;
    let b =
        |k: usize| u8::try_from(v[k]).map_err(|_| "input log: u8 field out of range".to_string());
    Ok(InputFrame {
        tick,
        move_x: i(0),
        move_y: i(1),
        yaw_md: i(2),
        pitch_md: i(3),
        focal_mm: i(4),
        focus_cm: i(5),
        aperture_x10: i(6),
        shutter_denom: i(7),
        iso: i(8),
        posture: b(9)?,
        shutter_press: b(10)?,
        floor_action: b(11)?,
        hide_spot: b(12)?,
        roll_md: if v.len() > 13 { i(13) } else { 0 },
    })
}

pub fn shot_digest(s: &ShotResult) -> Value {
    json!([
        s.shot_id,
        s.tick,
        s.score,
        s.subject_pm,
        s.timing_pm,
        s.flags
    ])
}

/// Header line, run-length frame lines, footer with the expected result.
pub fn write_log(w: &mut dyn Write, r: &RunResult) -> std::io::Result<()> {
    writeln!(
        w,
        "{}",
        json!({"stringer_log": 1, "abi": ABI_VERSION, "seed": r.seed, "fields": ["move_x","move_y","yaw_md","pitch_md","focal_mm","focus_cm","aperture_x10","shutter_denom","iso","posture","shutter_press","floor_action","hide_spot","roll_md"]})
    )?;
    let mut i = 0;
    while i < r.inputs.len() {
        let f = frame_fields(&r.inputs[i]);
        let mut n = 1;
        while i + n < r.inputs.len() && frame_fields(&r.inputs[i + n]) == f {
            n += 1;
        }
        writeln!(w, "{}", json!({"n": n, "f": f}))?;
        i += n;
    }
    let shots: Vec<Value> = r.shots.iter().map(shot_digest).collect();
    writeln!(
        w,
        "{}",
        json!({"end": {"ticks": r.ticks, "final_hash": format!("{:016x}", r.final_hash), "shots": shots}})
    )
}

pub struct InputLog {
    pub seed: u64,
    pub frames: Vec<InputFrame>,
    pub expect_hash: Option<u64>,
    pub expect_shots: Option<Value>,
}

pub fn read_log(r: &mut dyn BufRead) -> Result<InputLog, String> {
    let mut log = InputLog {
        seed: 0,
        frames: Vec::new(),
        expect_hash: None,
        expect_shots: None,
    };
    let mut header = false;
    for line in r.lines() {
        let line = line.map_err(|e| e.to_string())?;
        if line.trim().is_empty() {
            continue;
        }
        let v: Value = serde_json::from_str(&line).map_err(|e| e.to_string())?;
        if v.get("stringer_log").is_some() {
            log.seed = v["seed"].as_u64().ok_or("input log: header seed")?;
            header = true;
        } else if let Some(end) = v.get("end") {
            log.expect_hash = end["final_hash"]
                .as_str()
                .and_then(|h| u64::from_str_radix(h, 16).ok());
            log.expect_shots = end.get("shots").cloned();
        } else {
            let n = v["n"].as_u64().unwrap_or(1);
            let f: Vec<i64> = v["f"]
                .as_array()
                .ok_or("input log: frame line needs f")?
                .iter()
                .map(|x| x.as_i64().unwrap_or(0))
                .collect();
            for _ in 0..n {
                let t = log.frames.len() as u32;
                log.frames.push(frame_from(t, &f)?);
            }
        }
    }
    if !header {
        return Err("input log: missing header".into());
    }
    Ok(log)
}

pub fn replay(bundle: &Bundle, log: &InputLog) -> Result<RunResult, String> {
    let mut sim = Sim::new(bundle, log.seed)?;
    let mut it = log.frames.iter();
    let r = run(
        &mut sim,
        log.seed,
        u32::MAX,
        |_, _| it.next().copied(),
        None,
    )?;
    if let Some(h) = log.expect_hash {
        if h != r.final_hash {
            return Err(format!(
                "replay: final hash {:016x} != logged {h:016x}",
                r.final_hash
            ));
        }
    }
    if let Some(s) = &log.expect_shots {
        let got: Vec<Value> = r.shots.iter().map(shot_digest).collect();
        if &Value::Array(got) != s {
            return Err("replay: ShotResults differ from log".into());
        }
    }
    Ok(r)
}

// ---------------------------------------------------------------- oracle

enum Leg {
    Walk([i32; 2]),
    Up,
    Release,
    Done,
}

/// Oracle: the regression driver. Walks to a vantage for the seed's drawn site, crouches, shoots across the
/// chain. It reads sim internals (the site, the window) on purpose; it is never a player model (see cuebot).
pub struct Oracle {
    legs: Vec<Leg>,
    li: usize,
    stuck: u32,
    last: [i32; 2],
    pressed: bool,
    last_shot: u32,
    pub hide: u8,
}

impl Default for Oracle {
    fn default() -> Self {
        Oracle {
            legs: Vec::new(),
            li: 0,
            stuck: 0,
            last: [0, 0],
            pressed: false,
            last_shot: 0,
            hide: HIDE_BOOT,
        }
    }
}

impl Oracle {
    fn plan(&mut self, sim: &Sim) {
        let w = sim.world();
        let site = sim.schedule().site_name.as_str();
        let start = [sim.player().x, sim.player().y];
        let mut legs = Vec::new();
        let street = |legs: &mut Vec<Leg>, from: [i32; 2], to: [i32; 2]| {
            for p in w.path(from, to) {
                legs.push(Leg::Walk(p));
            }
        };
        if site == "site_courtyard" {
            street(&mut legs, start, [15400, 16200]);
        } else {
            let door = &w.links[0];
            street(&mut legs, start, door.a_pos);
            legs.push(Leg::Up);
            legs.push(Leg::Release);
            let stair = w.links[1].a_pos;
            legs.push(Leg::Walk(stair));
            for _ in 2..=5 {
                legs.push(Leg::Up);
                legs.push(Leg::Release);
            }
            let v = match site {
                "site_lane" => [13000, 14470],
                "site_main_west" => [11530, 11530],
                _ => [13000, 11530],
            };
            legs.push(Leg::Walk(v));
        }
        legs.push(Leg::Done);
        self.legs = legs;
    }

    fn want_shot(&self, sim: &Sim) -> bool {
        let s = sim.schedule();
        let t = sim.tick();
        let gap = if t >= s.window.0 && t < s.window.1 {
            30
        } else if t >= s.stage_ticks[1] {
            600
        } else {
            u32::MAX
        };
        gap != u32::MAX && t.saturating_sub(self.last_shot) >= gap
    }

    pub fn frame(&mut self, sim: &Sim) -> InputFrame {
        if self.legs.is_empty() {
            self.plan(sim);
        }
        let mut f = InputFrame::idle(sim.tick());
        f.hide_spot = self.hide;
        let p = sim.player();
        let pos = [p.x, p.y];
        match self.legs[self.li] {
            Leg::Walk(to) => {
                let (dx, dy) = ((to[0] - pos[0]) as i64, (to[1] - pos[1]) as i64);
                if len2(dx, dy) <= 20 || self.stuck > 90 {
                    self.li += 1;
                    self.stuck = 0;
                } else {
                    f.yaw_md = atan2_md(dy, dx);
                    f.move_y = 1000;
                    self.stuck = if pos == self.last { self.stuck + 1 } else { 0 };
                }
            }
            Leg::Up => {
                f.floor_action = FLOOR_UP;
                self.li += 1;
            }
            Leg::Release => self.li += 1,
            Leg::Done => {
                f.posture = POSTURE_CROUCH;
                let eye = sim.player_eye_pos();
                let site = sim.schedule().site_pos;
                let (dx, dy) = ((site[0] - eye[0]) as i64, (site[1] - eye[1]) as i64);
                let d = len2(dx, dy);
                f.yaw_md = atan2_md(dy, dx);
                f.pitch_md = atan2_md((120 - eye[2]) as i64, d);
                f.focal_mm = 85;
                f.focus_cm = stringer_core::score::fx::len3(dx, dy, (120 - eye[2]) as i64) as i32;
                if self.pressed {
                    self.pressed = false;
                } else if self.want_shot(sim) {
                    f.shutter_press = 1;
                    self.pressed = true;
                    self.last_shot = sim.tick();
                }
            }
        }
        self.last = pos;
        f
    }
}

pub fn oracle_run(
    bundle: &Bundle,
    seed: u64,
    max_ticks: u32,
    timeline: Option<&mut dyn Write>,
) -> Result<RunResult, String> {
    let mut sim = Sim::new(bundle, seed)?;
    let mut bot = Oracle::default();
    run(
        &mut sim,
        seed,
        max_ticks,
        |s, _| Some(bot.frame(s)),
        timeline,
    )
}

pub fn idle_run(
    bundle: &Bundle,
    seed: u64,
    max_ticks: u32,
    timeline: Option<&mut dyn Write>,
) -> Result<RunResult, String> {
    let mut sim = Sim::new(bundle, seed)?;
    run(
        &mut sim,
        seed,
        max_ticks,
        |s, _| Some(InputFrame::idle(s.tick())),
        timeline,
    )
}

// ---------------------------------------------------------------- golden

pub const GOLDEN_SEEDS: std::ops::RangeInclusive<u64> = 1..=10;

pub fn golden_entry(bundle: &Bundle, seed: u64) -> Result<Value, String> {
    let sim = Sim::new(bundle, seed)?;
    let s = sim.schedule().clone();
    let r = oracle_run(bundle, seed, u32::MAX, None)?;
    let o = r.last_out;
    Ok(json!({
        "seed": seed,
        "site": s.site_name,
        "jitter_s": s.jitter_s,
        "stage_ticks": s.stage_ids.iter().zip(&s.stage_ticks).map(|(k, t)| json!([k, t])).collect::<Vec<_>>(),
        "window": [s.window.0, s.window.1],
        "cue_ticks": s.cue_ids.iter().zip(s.cue_ticks.iter().zip(&s.cue_args)).map(|(k, (t, a))| json!([k, t, a])).collect::<Vec<_>>(),
        "ticks": r.ticks,
        "final_hash": format!("{:016x}", r.final_hash),
        "shots": r.shots.len(),
        "score_sum": r.shots.iter().map(|s| s.score as i64).sum::<i64>(),
        "flags": o.flags,
    }))
}

pub fn golden_all(bundle: &Bundle) -> Result<Value, String> {
    Ok(Value::Array(
        GOLDEN_SEEDS
            .map(|s| golden_entry(bundle, s))
            .collect::<Result<_, _>>()?,
    ))
}

pub fn golden_path() -> std::path::PathBuf {
    std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/golden_seeds.json")
}

pub fn golden_check(bundle: &Bundle) -> Result<(), String> {
    let want: Value = serde_json::from_str(
        &std::fs::read_to_string(golden_path()).map_err(|e| format!("read fixtures: {e}"))?,
    )
    .map_err(|e| e.to_string())?;
    let got = golden_all(bundle)?;
    let (w, g) = (
        want.as_array().ok_or("fixture not an array")?,
        got.as_array().unwrap(),
    );
    if w.len() != g.len() {
        return Err("golden: seed count differs".into());
    }
    for (a, b) in w.iter().zip(g) {
        if a != b {
            return Err(format!(
                "golden mismatch seed {}:\n want {a}\n  got {b}",
                a["seed"]
            ));
        }
    }
    Ok(())
}

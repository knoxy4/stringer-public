//! G2 scoring from a run's input log (GATES.md G2). The prompt opens at the sim's g2_tick (T-60 s before the
//! detention window) for G2_MARK_WINDOW_S. The marker is the player's position on the tick of the first
//! FLOOR_MARK press inside that window. With no press, the position at the window's end counts and the probe
//! says "auto". Pass = inside the sim's good-frame zone. The bench scores it, not the player.

use crate::{run, InputLog};
use stringer_core::score::fx::len2;
use stringer_core::*;

#[derive(Clone, Debug)]
pub struct Marker {
    pub seed: u64,
    pub site: String,
    pub prompt_tick: u32,
    pub mark_tick: u32,
    pub auto: bool,
    pub level: u8,
    pub pos: [i32; 2],
    pub dist_cm: i64,
    pub in_zone: bool,
}

pub fn score_log(bundle: &Bundle, log: &InputLog) -> Result<Marker, String> {
    let mut sim = Sim::new(bundle, log.seed)?;
    let g2 = sim.g2_tick();
    let close = g2 + G2_MARK_WINDOW_S * TICK_HZ;
    if (log.frames.len() as u32) < close {
        return Err(format!(
            "g2: log ends at tick {} before the marker window closes at {close} (the run must reach T-55 s)",
            log.frames.len()
        ));
    }
    let mut it = log.frames.iter();
    run(&mut sim, log.seed, g2, |_, _| it.next().copied(), None)?;
    let mut prev = log
        .frames
        .get(g2.saturating_sub(1) as usize)
        .map_or(0, |f| f.floor_action);
    let mut mark = None;
    while sim.tick() < close && !sim.day_over() {
        let f = *it
            .next()
            .ok_or("g2: log ran out inside the marker window")?;
        let t = sim.tick();
        sim.step(&f).map_err(|e| format!("{e:?}"))?;
        if mark.is_none() && f.floor_action == FLOOR_MARK && prev != FLOOR_MARK {
            mark = Some(t);
        }
        prev = f.floor_action;
        if mark.is_some() {
            break;
        }
    }
    let p = sim.player();
    let s = sim.schedule();
    Ok(Marker {
        seed: log.seed,
        site: s.site_name.clone(),
        prompt_tick: g2,
        mark_tick: mark.unwrap_or(sim.tick().saturating_sub(1)),
        auto: mark.is_none(),
        level: p.level,
        pos: [p.x, p.y],
        dist_cm: len2((p.x - s.site_pos[0]) as i64, (p.y - s.site_pos[1]) as i64),
        in_zone: sim.in_good_frame_zone(p.level, p.x, p.y),
    })
}

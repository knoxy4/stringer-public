use stringer_bench::*;
use stringer_core::*;

#[test]
fn replay_reproduces_hash_sequence_and_shots() {
    let b = Bundle::embedded();
    for seed in [2u64, 3, 9] {
        let live = oracle_run(&b, seed, u32::MAX, None).unwrap();
        assert!(live.shots.len() >= 10, "oracle should shoot");
        let mut buf = Vec::new();
        write_log(&mut buf, &live).unwrap();
        let log = read_log(&mut buf.as_slice()).unwrap();
        assert_eq!(log.frames, live.inputs, "RLE round-trip");
        let rep = replay(&b, &log).unwrap();
        assert_eq!(rep.hashes, live.hashes);
        assert_eq!(rep.shots, live.shots);
        assert_eq!(rep.final_hash, live.final_hash);
    }
}

#[test]
fn replay_detects_tampering() {
    let b = Bundle::embedded();
    let live = oracle_run(&b, 4, 12_000, None).unwrap();
    let mut buf = Vec::new();
    write_log(&mut buf, &live).unwrap();
    let mut log = read_log(&mut buf.as_slice()).unwrap();
    log.frames[500].move_x = 1000;
    assert!(replay(&b, &log).is_err());
}

#[test]
fn oracle_reaches_vantage() {
    let b = Bundle::embedded();
    for seed in 1..=10 {
        let sim = Sim::new(&b, seed).unwrap();
        let roof = sim.schedule().site_name != "site_courtyard";
        let r = oracle_run(&b, seed, 3000, None).unwrap();
        assert_eq!(r.last_out.player_level == 5, roof, "seed {seed}");
    }
}

#[test]
fn golden_fixtures_seeds_1_to_10() {
    golden_check(&Bundle::embedded()).unwrap();
}

#[test]
fn input_log_v1_without_roll_still_reads() {
    let log = "{\"stringer_log\":1,\"abi\":1,\"seed\":5}\n{\"n\":3,\"f\":[0,1000,0,0,50,1000,110,250,100,0,0,0,1]}\n";
    let l = read_log(&mut log.as_bytes()).unwrap();
    assert_eq!(l.frames.len(), 3);
    assert_eq!(l.frames[2].roll_md, 0);
    assert_eq!(l.frames[2].tick, 2);
}

#[test]
fn cuebot_g2_baseline() {
    use stringer_bench::cuebot::*;
    let b = Bundle::embedded();
    let mut hits = 0;
    for seed in 1..=20 {
        let p = cuebot_probe(&b, seed, true).unwrap();
        assert_eq!(p.tick, p.tick.max(1), "seed {seed}");
        hits += p.in_zone as u32;
    }
    // G2 pass bar is 3 of 5 (60%); the cues-only player model must clear it with margin.
    assert!(hits >= 14, "cuebot G2 baseline {hits}/20");
    let (r1, _) = cuebot_run(&b, 6, true, u32::MAX, None).unwrap();
    let (r2, _) = cuebot_run(&b, 6, true, u32::MAX, None).unwrap();
    assert_eq!(r1.hashes, r2.hashes);
}

/// G2 instrument: a FLOOR_MARK press inside the prompt window is scored where the player stood at that tick;
/// FLOOR_MARK never moves the player; a run with no press is scored at the window's end and flagged auto.
#[test]
fn g2_marker_is_scored_at_the_press() {
    use stringer_bench::g2::score_log;
    use stringer_core::*;
    let b = Bundle::embedded();
    for seed in [1u64, 2, 3] {
        let r = oracle_run(&b, seed, u32::MAX, None).unwrap();
        let g2 = Sim::new(&b, seed).unwrap().g2_tick();
        let mut log = InputLog {
            seed,
            frames: r.inputs.clone(),
            expect_hash: None,
            expect_shots: None,
        };
        let auto = score_log(&b, &log).unwrap();
        assert!(auto.auto);
        assert_eq!(auto.mark_tick, g2 + G2_MARK_WINDOW_S * TICK_HZ - 1);
        let press = g2 + 20;
        log.frames[press as usize].floor_action = FLOOR_MARK;
        let m = score_log(&b, &log).unwrap();
        assert!(!m.auto);
        assert_eq!(m.mark_tick, press);
        let mut sim = Sim::new(&b, seed).unwrap();
        for f in &r.inputs[..=press as usize] {
            sim.step(f).unwrap();
        }
        let p = sim.player();
        assert_eq!(m.pos, [p.x, p.y], "FLOOR_MARK must not move the player");
        assert_eq!(m.in_zone, sim.in_good_frame_zone(p.level, p.x, p.y));
        log.frames[(g2 - 1) as usize].floor_action = FLOOR_MARK;
        log.frames[press as usize].floor_action = 0;
        assert!(
            score_log(&b, &log).unwrap().auto,
            "a press held from before the prompt doesn't count"
        );
    }
}

/// The prompt flag only exists in G2 mode, only inside the window, and never touches the hash.
#[test]
fn g2_prompt_flag_window_and_hash() {
    use stringer_core::*;
    let b = Bundle::embedded();
    let r = oracle_run(&b, 4, u32::MAX, None).unwrap();
    let (mut on, mut off) = (Sim::new(&b, 4).unwrap(), Sim::new(&b, 4).unwrap());
    on.set_g2_prompt(true);
    let g2 = on.g2_tick();
    let mut seen = Vec::new();
    for f in &r.inputs {
        let (a, c) = (on.step(f).unwrap(), off.step(f).unwrap());
        assert_eq!(a.hash, c.hash);
        assert_eq!(c.flags & OUT_G2_PROMPT, 0);
        if a.flags & OUT_G2_PROMPT != 0 {
            seen.push(f.tick);
        }
    }
    let want: Vec<u32> = (g2..g2 + G2_MARK_WINDOW_S * TICK_HZ).collect();
    assert_eq!(seen, want);
}

/// The sim's cue table (served to UE by stringer_cue_line) and the cuebot's resolver agree on every cue it fires.
#[test]
fn sim_cue_lines_match_the_cuebot_resolver() {
    use stringer_bench::cuebot::cue_line;
    use stringer_core::*;
    let b = Bundle::embedded();
    for seed in 1..=12u64 {
        let r = oracle_run(&b, seed, u32::MAX, None).unwrap();
        let mut sim = Sim::new(&b, seed).unwrap();
        let mut heard = 0;
        for f in &r.inputs {
            let o = sim.step(f).unwrap();
            if o.cue_id != 0 {
                let (kind, line) = sim
                    .cue_line(o.cue_id, o.cue_arg)
                    .expect("fired cue must resolve");
                assert_eq!(
                    Some(line),
                    cue_line(&b, o.cue_id, o.cue_arg),
                    "seed {seed} cue {}",
                    o.cue_id
                );
                assert_eq!(kind, b.cues.cues[o.cue_id as usize - 1].kind);
                heard += 1;
            }
        }
        assert!(
            heard >= b.cues.cues.len() - 1,
            "seed {seed}: only {heard} cues fired"
        );
    }
}

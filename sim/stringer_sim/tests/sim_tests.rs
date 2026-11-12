use stringer_core::rng::SplitMix64;
use stringer_core::score::fx::len2;
use stringer_core::world::Eye;
use stringer_core::*;

fn bundle() -> Bundle {
    Bundle::embedded()
}

/// Pseudo-random but reproducible player input: walks, turns, changes posture, shoots.
fn scripted(t: u32, r: &mut SplitMix64) -> InputFrame {
    let mut f = InputFrame::idle(t);
    f.move_y = r.range(-200, 1000);
    f.move_x = r.range(-500, 500);
    f.yaw_md = (t as i32 * 37) % 360_000;
    f.pitch_md = r.range(-5000, 5000);
    f.posture = (t / 900 % 3) as u8;
    f.shutter_press = (t % 400 == 0) as u8;
    f
}

fn hashes(seed: u64, ticks: u32) -> Vec<u64> {
    let mut sim = Sim::new(&bundle(), seed).unwrap();
    let mut r = SplitMix64(seed);
    let mut out = Vec::new();
    while sim.tick() < ticks && !sim.day_over() {
        let t = sim.tick();
        out.push(sim.step(&scripted(t, &mut r)).unwrap().hash);
    }
    out
}

#[test]
fn same_seed_same_hash_sequence() {
    let a = hashes(11, 13_500);
    let b = hashes(11, 13_500);
    assert!(a.len() > 10_000);
    assert_eq!(a, b);
}

#[test]
fn different_seeds_diverge() {
    let a = hashes(1, 3000);
    let b = hashes(2, 3000);
    assert_ne!(a.last(), b.last());
}

#[test]
fn per_seed_variation() {
    let b = bundle();
    let mut sites = std::collections::BTreeSet::new();
    let mut jitters = std::collections::BTreeSet::new();
    let mut variants = std::collections::BTreeSet::new();
    for seed in 1..=20 {
        let s = Sim::new(&b, seed).unwrap().schedule().clone();
        sites.insert(s.site);
        jitters.insert(s.jitter_s);
        variants.insert(s.cue_args.clone());
        assert!(s.jitter_s.abs() <= 60);
        // Every cue fires within lead_range_s of its stage, at its per-site lead when it has one.
        let [lo, hi] = b.cues.lead_range_s;
        for (k, c) in b.cues.cues.iter().enumerate() {
            let st = b
                .events
                .stages
                .iter()
                .position(|x| x.id == c.stage)
                .unwrap();
            let lead = s.stage_ticks[st] - s.cue_ticks[k];
            assert!(
                (lo * 30..=hi * 30).contains(&lead),
                "cue {} lead {lead}",
                c.id
            );
            let base = *c.lead_s_by_site.get(&s.site_name).unwrap_or(&c.lead_s);
            let j = c.lead_jitter_s;
            assert!(
                ((base - j) * 30..=(base + j) * 30).contains(&lead),
                "cue {} lead {lead} vs base {base}s on {}",
                c.id,
                s.site_name
            );
        }
        // Site-specific radio line names the drawn site.
        let rs = b
            .cues
            .cues
            .iter()
            .position(|c| c.id == "radio_site")
            .unwrap();
        assert_eq!(s.cue_args[rs] / b.cues.variants as u16, s.site as u16);
    }
    assert!(
        sites.len() >= 3,
        "detention site varied over only {} sites",
        sites.len()
    );
    assert!(jitters.len() >= 10);
    assert!(variants.len() >= 10);
}

#[test]
fn faction_counts_and_aftermath_medics() {
    let b = bundle();
    let mut sim = Sim::new(&b, 5).unwrap();
    let count = |sim: &Sim, f: u8| sim.agents().iter().filter(|a| a.faction == f).count();
    assert_eq!(
        (
            count(&sim, 0),
            count(&sim, 1),
            count(&sim, 2),
            count(&sim, 3)
        ),
        (6, 4, 20, 2)
    );
    assert!(sim.agents().len() <= MAX_AGENTS);
    let s = sim.schedule().clone();
    let active_medics = |sim: &Sim| {
        sim.agents()
            .iter()
            .filter(|a| a.faction == 3 && a.flags & AGENT_ACTIVE != 0)
            .count()
    };
    let mut detainees_at_site = 0;
    while !sim.day_over() {
        let t = sim.tick();
        sim.step(&InputFrame::idle(t)).unwrap();
        if t + 1 == s.window.0 {
            detainees_at_site = sim
                .agents()
                .iter()
                .filter(|a| a.flags & AGENT_DETAINEE != 0)
                .filter(|a| {
                    score::fx::len2((a.x - s.site_pos[0]) as i64, (a.y - s.site_pos[1]) as i64)
                        < 400
                })
                .count();
        }
        if t + 1 < s.stage_ticks[4] {
            assert_eq!(
                active_medics(&sim),
                0,
                "medics before aftermath at tick {t}"
            );
        }
    }
    assert_eq!(
        detainees_at_site, 3,
        "family must reach the site before the window"
    );
    assert_eq!(active_medics(&sim), 2);
}

#[test]
fn los_blocks_and_parapet() {
    let sim = Sim::new(&bundle(), 1).unwrap();
    let w = sim.world();
    let street = |x, y, z| Eye {
        p: [x, y, z],
        inside: 0,
        roof: 0,
    };
    // Across open Main St.
    assert!(w.los(street(2000, 10000, 165), street(18000, 10000, 165)));
    // Through the four-storey building at street level.
    assert!(!w.los(street(13000, 11000, 165), street(13000, 15000, 165)));
    // Over it from far above.
    assert!(w.los(street(13000, 11000, 2500), street(13000, 15500, 2500)));
    // Roof edge: crouching clears the 90 cm parapet, prone doesn't.
    let roof = |z| w.eye_on(5, [13000, 11530, 1200 + z]);
    assert!(w.los(roof(100), street(13000, 9000, 165)));
    assert!(!w.los(roof(30), street(13000, 9000, 165)));
    // Interior floor sees out (windows everywhere).
    assert!(w.los(w.eye_on(3, [13000, 12000, 765]), street(13000, 9000, 165)));
    // Courtyard is reachable at street level.
    assert!(!w.path([10000, 10000], [15500, 18100]).is_empty());
}

fn run_until(sim: &mut Sim, t_end: u32, f: impl Fn(u32) -> InputFrame) {
    while sim.tick() < t_end && !sim.day_over() {
        let t = sim.tick();
        sim.step(&f(t)).unwrap();
    }
}

/// Stand the player 10 m in front of a militia gunman, facing him, through the detention window.
fn detention_case(seed: u64, hide: u8) -> Option<(bool, bool)> {
    let mut sim = Sim::new(&bundle(), seed).unwrap();
    let w0 = sim.schedule().window.0;
    let mut f = InputFrame::idle(0);
    f.hide_spot = hide;
    run_until(&mut sim, w0, |t| InputFrame { tick: t, ..f });
    let m = sim
        .agents()
        .iter()
        .find(|a| a.faction == 1 && a.flags & AGENT_ACTIVE != 0)?
        .clone();
    let (s, c) = (
        score::fx::sin_md(m.yaw_md) as i64,
        score::fx::cos_md(m.yaw_md) as i64,
    );
    let p = [
        m.x + (1000 * c / 65536) as i32,
        m.y + (1000 * s / 65536) as i32,
    ];
    if !sim.world().walkable(0, p[0], p[1]) {
        return None;
    }
    sim.debug_place_player(0, p[0], p[1]);
    run_until(&mut sim, w0 + 300, |t| InputFrame { tick: t, ..f });
    Some((sim.player().detained, sim.player().confiscated))
}

#[test]
fn detection_in_window_detains_and_confiscation_follows_hide_spot() {
    let (mut bag, mut decoy, mut cases) = (0, 0, 0);
    for seed in 1..=40 {
        let (Some((d1, c_bag)), Some((d2, c_decoy))) = (
            detention_case(seed, HIDE_BAG),
            detention_case(seed, HIDE_DECOY),
        ) else {
            continue;
        };
        assert!(
            d1 && d2,
            "seed {seed}: standing 10 m in front of militia must be detained"
        );
        cases += 1;
        bag += c_bag as i32;
        decoy += c_decoy as i32;
    }
    assert!(cases >= 20, "only {cases} usable cases");
    // bag 0.8 vs decoy 0.1
    assert!(bag * 10 >= cases * 6, "bag {bag}/{cases}");
    assert!(decoy * 10 <= cases * 3, "decoy {decoy}/{cases}");
}

/// Outside the window: `ahead_cm` in front of a militia gunman holding the checkpoint, for 20 s before the escort starts.
fn outside_window_case(seed: u64, ahead_cm: i64) -> Option<(u32, bool)> {
    let mut sim = Sim::new(&bundle(), seed).unwrap();
    let w0 = sim.schedule().window.0;
    run_until(&mut sim, w0 - 2700, InputFrame::idle);
    let m = sim
        .agents()
        .iter()
        .find(|a| a.faction == 1 && a.flags & AGENT_ACTIVE != 0 && a.vx == 0 && a.vy == 0)?
        .clone();
    let (s, c) = (
        score::fx::sin_md(m.yaw_md) as i64,
        score::fx::cos_md(m.yaw_md) as i64,
    );
    let p = [
        m.x + (ahead_cm * c / 65536) as i32,
        m.y + (ahead_cm * s / 65536) as i32,
    ];
    if !sim.world().walkable(0, p[0], p[1]) {
        return None;
    }
    // A far case only counts when the rest of the cell isn't near that spot either.
    let crowded = sim.agents().iter().any(|a| {
        a.faction == 1 && a.id != m.id && len2((a.x - p[0]) as i64, (a.y - p[1]) as i64) < 1000
    });
    if ahead_cm > 1000 && crowded {
        return None;
    }
    sim.debug_place_player(0, p[0], p[1]);
    let mut peak = 0;
    while sim.tick() < w0 - 2100 {
        let t = sim.tick();
        sim.step(&InputFrame::idle(t)).unwrap();
        peak = peak.max(sim.detection_pm());
    }
    Some((peak, sim.player().detained))
}

#[test]
fn outside_the_window_militia_only_mind_someone_close() {
    let (mut near, mut far) = (0, 0);
    for seed in 1..=20 {
        if let Some((_, detained)) = outside_window_case(seed, 400) {
            near += 1;
            assert!(
                detained,
                "seed {seed}: 4 m in front of militia for 20 s must end in a search"
            );
        }
        if let Some((peak, detained)) = outside_window_case(seed, 1500) {
            far += 1;
            assert!(
                peak == 0 && !detained,
                "seed {seed}: 15 m away is outside their range before the window"
            );
        }
    }
    assert!(
        near >= 5 && far >= 5,
        "only {near} near and {far} far cases"
    );
}

/// Player stands in the line of fire 8 m from the squad through the dispersal.
fn stray_case(seed: u64, posture: u8) -> (bool, Sim) {
    let mut sim = Sim::new(&bundle(), seed).unwrap();
    let disp = sim.schedule().stage_ticks[3];
    run_until(&mut sim, disp - 30, InputFrame::idle);
    let mut f = InputFrame::idle(0);
    f.shutter_press = 1;
    let t = sim.tick();
    sim.step(&InputFrame { tick: t, ..f }).unwrap(); // one frame on the roll before it goes
    let a = sim
        .agents()
        .iter()
        .find(|a| a.faction == 0)
        .unwrap()
        .clone();
    let g = sim.world().zones["gather"];
    let d = score::fx::len2((g[0] - a.x) as i64, (g[1] - a.y) as i64).max(1);
    let p = [
        a.x + ((g[0] - a.x) as i64 * 800 / d) as i32,
        a.y + ((g[1] - a.y) as i64 * 800 / d) as i32,
    ];
    sim.debug_place_player(0, p[0], p[1]);
    run_until(&mut sim, disp + 30 * 30, |t| InputFrame {
        tick: t,
        posture,
        ..InputFrame::idle(t)
    });
    (sim.player().hit, sim)
}

#[test]
fn stray_fire_hits_end_the_day_and_lose_film() {
    let mut stand_hits = 0;
    let mut prone_hits = 0;
    for seed in 1..=40 {
        let (hit, sim) = stray_case(seed, POSTURE_STAND);
        if hit {
            stand_hits += 1;
            assert!(sim.day_over());
            assert!(sim.player().film_lost);
            assert_eq!(sim.player().frames_left, 0);
            assert!(sim.shots().iter().all(|s| s.flags & SHOT_LOST != 0));
        }
        prone_hits += stray_case(seed, POSTURE_PRONE).0 as i32;
    }
    assert!(stand_hits >= 3, "stand hits {stand_hits}");
    assert!(
        prone_hits < stand_hits,
        "prone {prone_hits} vs stand {stand_hits}"
    );
}

#[test]
fn floor_graph_door_stairs_roof_and_extract() {
    let mut sim = Sim::new(&bundle(), 1).unwrap();
    let w = sim.world().clone();
    let step = |sim: &mut Sim, fa: u8| {
        let t = sim.tick();
        sim.step(&InputFrame {
            floor_action: fa,
            ..InputFrame::idle(t)
        })
        .unwrap();
    };
    sim.debug_place_player(0, w.links[0].a_pos[0], w.links[0].a_pos[1]);
    step(&mut sim, FLOOR_UP);
    assert_eq!(sim.player().level, 1);
    step(&mut sim, FLOOR_UP); // held: edge-triggered, no second hop
    assert_eq!(sim.player().level, 1);
    sim.debug_place_player(1, w.links[1].a_pos[0], w.links[1].a_pos[1]);
    for lv in 2..=5 {
        step(&mut sim, FLOOR_NONE);
        step(&mut sim, FLOOR_UP);
        assert_eq!(sim.player().level, lv);
    }
    assert_eq!(sim.player_eye_pos()[2], 1200 + 165);
    // Walking off the roof edge is blocked.
    let t = sim.tick();
    sim.debug_place_player(5, 13000, 11520);
    sim.step(&InputFrame {
        move_y: 1000,
        yaw_md: -90_000,
        ..InputFrame::idle(t)
    })
    .unwrap();
    assert!(sim.player().y >= 11500);
    step(&mut sim, FLOOR_NONE);
    sim.debug_place_player(5, w.links[4].b_pos[0], w.links[4].b_pos[1]);
    step(&mut sim, FLOOR_DOWN);
    assert_eq!(sim.player().level, 4);
    let safe = w.zones["safehouse"];
    sim.debug_place_player(0, safe[0], safe[1]);
    step(&mut sim, FLOOR_EXTRACT);
    assert!(sim.day_over() && sim.player().extracted && !sim.player().film_lost);
}

#[test]
fn player_moves_relative_to_yaw() {
    let mut sim = Sim::new(&bundle(), 1).unwrap();
    let (x0, y0) = (sim.player().x, sim.player().y);
    for t in 0..30 {
        sim.step(&InputFrame {
            move_y: 1000,
            yaw_md: 0,
            ..InputFrame::idle(t)
        })
        .unwrap();
    }
    assert_eq!(
        (sim.player().x - x0, sim.player().y - y0),
        (400, 0),
        "1 s at 400 cm/s along +X"
    );
}

#[test]
fn map_is_compact_and_sources_are_float_free() {
    let map = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../data/map/block01.grid.json"
    ));
    assert!(map.len() < 16_000);
    for (name, src) in [
        ("sim.rs", include_str!("../src/sim.rs")),
        ("world.rs", include_str!("../src/world.rs")),
        ("rng.rs", include_str!("../src/rng.rs")),
        ("abi.rs", include_str!("../src/abi.rs")),
        ("data.rs", include_str!("../src/data.rs")),
        (
            "score/lib.rs",
            include_str!("../../stringer_score/src/lib.rs"),
        ),
        (
            "score/fx.rs",
            include_str!("../../stringer_score/src/fx.rs"),
        ),
        (
            "score/weights.rs",
            include_str!("../../stringer_score/src/weights.rs"),
        ),
    ] {
        for bad in [
            "f32",
            "f64",
            "HashMap",
            "HashSet",
            "Instant",
            "SystemTime",
            "thread::",
        ] {
            assert!(!src.contains(bad), "{name} contains {bad}");
        }
    }
}

/// H3: instants happen, they're short, and the detention and the dispersal each have one.
#[test]
fn the_day_has_instants_and_they_are_brief() {
    for seed in [1u64, 2, 3] {
        let mut sim = Sim::new(&bundle(), seed).unwrap();
        let s = sim.schedule().clone();
        let (mut ticks_with, mut near_window, mut at_dispersal) = (0u32, false, false);
        while !sim.day_over() {
            let t = sim.tick();
            sim.step(&InputFrame::idle(t)).unwrap();
            if sim.apex_count() > 0 {
                ticks_with += 1;
                near_window |= t + 1800 >= s.window.0 && t <= s.window.1 + 30;
                at_dispersal |= t >= s.stage_ticks[3] && t < s.stage_ticks[3] + 60;
            }
        }
        assert!(near_window, "seed {seed}: no instant around the detention");
        assert!(
            at_dispersal,
            "seed {seed}: no instant when the firing starts"
        );
        assert!(
            ticks_with < 900,
            "seed {seed}: someone is at an instant for {ticks_with} ticks; it should be rare"
        );
    }
}

#[test]
fn people_do_not_stack() {
    for seed in [1u64, 4, 7] {
        let mut sim = Sim::new(&bundle(), seed).unwrap();
        let mut worst = 0usize;
        while !sim.day_over() {
            let t = sim.tick();
            sim.step(&InputFrame::idle(t)).unwrap();
            if t % 30 != 0 || t < 600 {
                continue;
            }
            let p: Vec<&Agent> = sim
                .agents()
                .iter()
                .filter(|a| a.flags & AGENT_ACTIVE != 0 && a.flags & AGENT_VEHICLE == 0)
                .collect();
            for a in &p {
                assert!(
                    sim.world().walkable(0, a.x, a.y),
                    "seed {seed} t{t}: agent {} off the walkable ground",
                    a.id
                );
            }
            let mut stacked = 0;
            for i in 0..p.len() {
                for j in i + 1..p.len() {
                    // Someone running for an exit can brush past another person for a tick: they outrun the push.
                    let running = |a: &Agent| score::fx::len2(a.vx as i64, a.vy as i64) > 300;
                    if running(p[i]) || running(p[j]) {
                        continue;
                    }
                    if score::fx::len2((p[i].x - p[j].x) as i64, (p[i].y - p[j].y) as i64) < 20 {
                        stacked += 1;
                    }
                }
            }
            worst = worst.max(stacked);
        }
        assert_eq!(worst, 0, "seed {seed}: people within 20 cm of each other");
    }
}

#[test]
fn roll_is_logged_and_lowers_the_horizon_term() {
    let shoot = |roll: i32| {
        let mut sim = Sim::new(&bundle(), 2).unwrap();
        let f = InputFrame {
            shutter_press: 1,
            roll_md: roll,
            ..InputFrame::idle(0)
        };
        sim.step(&f).unwrap();
        (*sim.shot(0).unwrap(), sim.player().roll_md, sim.hash())
    };
    let (level, r0, h0) = shoot(0);
    let (tilt, r1, h1) = shoot(12_000);
    assert_eq!((r0, r1), (0, 12_000));
    assert_ne!(h0, h1, "roll is part of the hashed state");
    assert_eq!(level.horizon_pm, 1000);
    assert!(tilt.horizon_pm < level.horizon_pm);
}

#[test]
fn weights_are_data() {
    let mut b = bundle();
    let mut w = b.weights.clone();
    w.horizon = 500;
    w.subject = 0;
    b.weights = w;
    let shot = |b: &Bundle| {
        let mut sim = Sim::new(b, 3).unwrap();
        sim.step(&InputFrame {
            shutter_press: 1,
            pitch_md: -60_000,
            ..InputFrame::idle(0)
        })
        .unwrap();
        sim.shot(0).unwrap().score
    };
    assert_ne!(shot(&b), shot(&bundle()));
    b.weights.action_stages = vec!["no_such_stage".into()];
    assert!(Sim::new(&b, 1).is_err());
}

#[test]
fn good_frame_zone_is_near_the_site_with_a_view() {
    let sim = Sim::new(&bundle(), 1).unwrap();
    let s = sim.schedule().site_pos;
    assert!(sim.in_good_frame_zone(0, s[0], s[1] - 500));
    assert!(!sim.in_good_frame_zone(0, s[0], s[1] - 4000));
    assert!(!sim.in_good_frame_zone(0, 1500, 10600));
}

/// D15: the courtyard's site call and crowd drift come ~T-120 s, and the crowd takes the site-only
/// transition (watch_site_approach) while other sites keep the plain drift.
#[test]
fn courtyard_called_early_and_crowd_reads_it() {
    let b = bundle();
    let lead = |seed: u64, id: &str| {
        let s = Sim::new(&b, seed).unwrap().schedule().clone();
        let k = s.cue_ids.iter().position(|c| c == id).unwrap();
        let st = s.stage_ids.iter().position(|x| x == "detention").unwrap();
        (
            s.site_name.clone(),
            (s.stage_ticks[st] - s.cue_ticks[k]) / 30,
        )
    };
    let (mut court, mut other) = (0, 0);
    for seed in 1..=40 {
        let (site, r) = lead(seed, "radio_site");
        let (_, d) = lead(seed, "crowd_drift");
        if site == "site_courtyard" {
            assert!(
                (115..=125).contains(&r) && (115..=125).contains(&d),
                "seed {seed}"
            );
            court += 1;
        } else {
            assert!(r <= 85 && d <= 75, "seed {seed}");
            other += 1;
        }
    }
    assert!(court > 0 && other > 0);
    // Seed 1 is a courtyard seed, seed 2 is not (golden fixtures).
    for (seed, want) in [(1u64, true), (2, false)] {
        let mut sim = Sim::new(&b, seed).unwrap();
        let k = sim
            .schedule()
            .cue_ids
            .iter()
            .position(|c| c == "crowd_drift")
            .unwrap();
        let t_drift = sim.schedule().cue_ticks[k];
        while sim.tick() < t_drift + 60 {
            let t = sim.tick();
            sim.step(&InputFrame::idle(t)).unwrap();
        }
        // Civilians walking at the courtyard approach pace. Speed reads in whole cm per tick, so 140 shows as 120 to 150
        // by heading; the plain drift (100) stays under 110.
        let fast = sim
            .agents()
            .iter()
            .filter(|a| a.faction == 2 && a.flags & AGENT_DETAINEE == 0)
            .filter(|a| (120..=160).contains(&len2(a.vx as i64, a.vy as i64)))
            .count();
        assert_eq!(
            fast >= 8,
            want,
            "seed {seed}: {fast} civilians at approach pace"
        );
    }
}

#[test]
fn site_keyed_transition_rejects_unknown_site() {
    let mut b = bundle();
    let g = &mut b
        .factions
        .iter_mut()
        .find(|f| f.faction == "crowd")
        .unwrap()
        .groups[1];
    let on = &mut g.states.get_mut("watch").unwrap().on;
    let t = on.get("cue:crowd_drift").unwrap().clone();
    on.insert("cue:crowd_drift@site_nowhere".into(), t);
    let e = Sim::new(&b, 1).err().unwrap();
    assert!(e.contains("unknown site"), "{e}");
}

/// A misspelled data key must fail the load and name the key (audit m1): serde used to default it silently.
#[test]
fn unknown_data_keys_are_rejected_by_name() {
    macro_rules! d {
        ($p:literal) => {
            include_str!(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/", $p))
        };
    }
    let factions = [
        d!("factions/army.json"),
        d!("factions/militia.json"),
        d!("factions/crowd.json"),
        d!("factions/medics.json"),
        d!("factions/vehicles.json"),
    ];
    let load = |cues: &str, weights: &str| {
        Bundle::from_strs(
            d!("map/block01.grid.json"),
            &factions,
            d!("events/day01.json"),
            cues,
            d!("anims/manifest.json"),
            weights,
        )
    };
    let weights = d!("scoring/weights.json");
    assert!(load(d!("cues/day01.json"), weights).is_ok());
    let typo = d!("cues/day01.json").replacen("\"lead_s_by_site\"", "\"lead_s_by_sites\"", 1);
    let err = load(&typo, weights).expect_err("typo must not load");
    assert!(err.contains("unknown field `lead_s_by_sites`"), "{err}");
    let wtypo = weights.replacen("\"value\"", "\"valu\"", 1);
    let err = load(d!("cues/day01.json"), &wtypo).expect_err("weights typo must not load");
    assert!(err.contains("unknown field `valu`"), "{err}");
}

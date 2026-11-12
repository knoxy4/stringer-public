//! The header's "@offset" / "SIZE n ALIGN a" comments must match the Rust repr(C) structs exactly.
use std::collections::BTreeMap;
use std::mem::{align_of, offset_of, size_of};
use stringer_core::*;

const HEADER: &str = include_str!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/../include/stringer_abi.h"
));

// Pinned sizes (also stated in the header).
const SIZES: [(&str, usize, usize); 4] = [
    ("InputFrame", 48, 4),
    ("StepOut", 56, 8),
    ("AgentPose", 28, 4),
    ("ShotResult", 100, 4),
];

macro_rules! fields {
    ($t:ty; $($f:ident),* $(,)?) => {
        (size_of::<$t>(), align_of::<$t>(), vec![$((stringify!($f), offset_of!($t, $f))),*])
    };
}

type Layout = (usize, usize, Vec<(&'static str, usize)>);

fn rust_layouts() -> BTreeMap<&'static str, Layout> {
    let mut m = BTreeMap::new();
    m.insert("InputFrame", fields!(InputFrame; tick, move_x, move_y, yaw_md, pitch_md, focal_mm, focus_cm, aperture_x10, shutter_denom, iso, posture, shutter_press, floor_action, hide_spot, roll_md));
    m.insert("StepOut", fields!(StepOut; hash, tick, flags, player_x, player_y, player_z, player_yaw_md, player_pitch_md, detection_pm, last_shot_id, agent_count, cue_id, cue_arg, stage, player_level, player_posture, frames_left, hide_spot, reserved0));
    m.insert("AgentPose", fields!(AgentPose; id, faction, group, x, y, z, yaw_md, vx_cm_s, vy_cm_s, anim, state, flags));
    m.insert("ShotResult", fields!(ShotResult; shot_id, tick, cam_x, cam_y, cam_z, yaw_md, pitch_md, focal_mm, focus_cm, aperture_x10, shutter_denom, iso, score, subject_pm, face_pm, timing_pm, focus_pm, blur_pm, exposure_pm, horizon_pm, subjects_visible, primary_agent, stage, level, flags, posture, shake_um, yaw_rate_md_s, proximity_pm));
    m
}

fn header_layouts() -> BTreeMap<String, Layout> {
    let mut out = BTreeMap::new();
    let mut cur: Option<(String, Vec<(&'static str, usize)>)> = None;
    for line in HEADER.lines() {
        let l = line.trim();
        if let Some(rest) = l.strip_prefix("typedef struct ") {
            if rest.ends_with('{') {
                cur = Some((rest.trim_end_matches('{').trim().to_string(), Vec::new()));
                continue;
            }
        }
        let Some((name, fields)) = cur.as_mut() else {
            continue;
        };
        if l.starts_with('}') {
            let tail = l
                .split("SIZE")
                .nth(1)
                .expect("struct close needs SIZE comment");
            let nums: Vec<usize> = tail
                .split(|c: char| !c.is_ascii_digit())
                .filter(|s| !s.is_empty())
                .map(|s| s.parse().unwrap())
                .collect();
            out.insert(name.clone(), (nums[0], nums[1], std::mem::take(fields)));
            cur = None;
        } else if let Some((decl, comment)) = l.split_once(';') {
            let fname = decl.split_whitespace().last().unwrap();
            let off: usize = comment
                .split('@')
                .nth(1)
                .expect("field needs @offset")
                .split_whitespace()
                .next()
                .unwrap()
                .parse()
                .unwrap();
            fields.push((Box::leak(fname.to_string().into_boxed_str()), off));
        }
    }
    out
}

#[test]
fn abi_sizes_pinned() {
    let r = rust_layouts();
    for (name, size, align) in SIZES {
        assert_eq!(r[name].0, size, "{name} size");
        assert_eq!(r[name].1, align, "{name} align");
    }
}

#[test]
fn header_matches_rust_byte_for_byte() {
    let h = header_layouts();
    let r = rust_layouts();
    assert_eq!(h.len(), r.len(), "struct count");
    for (name, (size, align, fields)) in &r {
        let (hs, ha, hf) = &h[*name];
        assert_eq!((hs, ha), (size, align), "{name} size/align header vs rust");
        assert_eq!(hf, fields, "{name} field names/offsets header vs rust");
    }
}

/// Every `#define STRINGER_<NAME>` with an integer value must equal the Rust constant of the same name.
#[test]
fn header_constants_match_rust() {
    let rust: BTreeMap<&str, u64> = [
        ("ABI_VERSION", ABI_VERSION as u64),
        ("MAX_AGENTS", MAX_AGENTS as u64),
        ("ROLL_FRAMES", ROLL_FRAMES as u64),
        ("TICK_HZ", TICK_HZ as u64),
        ("POSTURE_STAND", POSTURE_STAND as u64),
        ("POSTURE_CROUCH", POSTURE_CROUCH as u64),
        ("POSTURE_PRONE", POSTURE_PRONE as u64),
        ("FLOOR_NONE", FLOOR_NONE as u64),
        ("FLOOR_UP", FLOOR_UP as u64),
        ("FLOOR_DOWN", FLOOR_DOWN as u64),
        ("FLOOR_EXTRACT", FLOOR_EXTRACT as u64),
        ("FLOOR_MARK", FLOOR_MARK as u64),
        ("HIDE_BAG", HIDE_BAG as u64),
        ("HIDE_BOOT", HIDE_BOOT as u64),
        ("HIDE_DECOY", HIDE_DECOY as u64),
        ("OUT_SHOT_TAKEN", OUT_SHOT_TAKEN as u64),
        ("OUT_SEARCHING", OUT_SEARCHING as u64),
        ("OUT_HIT", OUT_HIT as u64),
        ("OUT_DAY_OVER", OUT_DAY_OVER as u64),
        ("OUT_FILM_LOST", OUT_FILM_LOST as u64),
        ("OUT_GUNFIRE", OUT_GUNFIRE as u64),
        ("OUT_WINDOW", OUT_WINDOW as u64),
        ("OUT_EXTRACTED", OUT_EXTRACTED as u64),
        ("OUT_DETAINED_NOW", OUT_DETAINED_NOW as u64),
        ("OUT_G2_PROMPT", OUT_G2_PROMPT as u64),
        ("G2_MARK_WINDOW_S", G2_MARK_WINDOW_S as u64),
        ("AGENT_ACTIVE", AGENT_ACTIVE as u64),
        ("AGENT_DETAINEE", AGENT_DETAINEE as u64),
        ("AGENT_ARMED", AGENT_ARMED as u64),
        ("AGENT_FIRING", AGENT_FIRING as u64),
        ("AGENT_VEHICLE", AGENT_VEHICLE as u64),
    ]
    .into_iter()
    .collect();
    let mut seen = 0;
    for line in HEADER.lines() {
        let Some(rest) = line.trim().strip_prefix("#define STRINGER_") else {
            continue;
        };
        let Some((name, val)) = rest.split_once(char::is_whitespace) else {
            continue;
        };
        let Some(&want) = rust.get(name) else {
            continue;
        };
        let val = val.split("/*").next().unwrap().trim();
        let v: String = val.chars().filter(|c| !"() ".contains(*c)).collect();
        let num = |t: &str| {
            t.trim_end_matches('u')
                .parse::<u64>()
                .unwrap_or_else(|_| panic!("#define {name} {val}"))
        };
        let got = match v.split_once("<<") {
            Some((a, b)) => num(a) << num(b),
            None => num(&v),
        };
        assert_eq!(got, want, "STRINGER_{name}: header {got} != rust {want}");
        seen += 1;
    }
    assert_eq!(
        seen,
        rust.len(),
        "every pinned constant must appear in the header"
    );
}

/// The header's own STRINGER_SASSERT lines (what the UE compiler enforces) must agree with Rust: a size or an
/// offset changed in the comments but not in the asserts breaks the UE build (it did, 2026-10-29).
#[test]
fn header_static_asserts_match_rust() {
    let rust = rust_layouts();
    let mut checked = 0;
    for line in HEADER
        .lines()
        .filter(|l| l.trim_start().starts_with("STRINGER_SASSERT("))
    {
        let mut rest = line;
        while let Some(i) = rest.find("sizeof(") {
            rest = &rest[i + 7..];
            let (name, tail) = rest.split_once(')').unwrap();
            let n: usize = tail
                .trim_start()
                .trim_start_matches("==")
                .trim()
                .split(|c: char| !c.is_ascii_digit())
                .next()
                .unwrap()
                .parse()
                .unwrap();
            assert_eq!(
                rust[name].0, n,
                "STRINGER_SASSERT sizeof({name}) == {n}, rust says {}",
                rust[name].0
            );
            checked += 1;
        }
        let mut rest = line;
        while let Some(i) = rest.find("offsetof(") {
            rest = &rest[i + 9..];
            let (args, tail) = rest.split_once(')').unwrap();
            let (ty, field) = args.split_once(',').unwrap();
            let n: usize = tail
                .trim_start()
                .trim_start_matches("==")
                .trim()
                .split(|c: char| !c.is_ascii_digit())
                .next()
                .unwrap()
                .parse()
                .unwrap();
            let off = rust[ty.trim()]
                .2
                .iter()
                .find(|(f, _)| *f == field.trim())
                .unwrap_or_else(|| panic!("no field {field}"))
                .1;
            assert_eq!(
                off, n,
                "STRINGER_SASSERT offsetof({ty}, {field}) == {n}, rust says {off}"
            );
            checked += 1;
        }
    }
    assert!(checked >= 12, "only {checked} asserts parsed");
}

//! C ABI v2 over stringer_core. Builds as stringer_sim.dll / libstringer_sim.so.
//! JSON only at create. Every entry point catches panics; errors go to stringer_last_error().

use std::cell::RefCell;
use std::ffi::{c_char, c_int, c_void, CStr, CString};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::path::Path;
use stringer_core::*;

pub const OK: c_int = 0;
pub const DAY_OVER: c_int = 1;
pub const ERR_NULL: c_int = -1;
pub const ERR_TICK: c_int = -2;
pub const ERR_PANIC: c_int = -3;
pub const ERR_NO_SHOT: c_int = -4;
pub const ERR_NO_CUE: c_int = -5;
pub const ERR_BUF: c_int = -6;

thread_local! {
    static LAST_ERR: RefCell<CString> = RefCell::new(CString::default());
}

fn set_err(msg: impl Into<String>) {
    let s = msg.into().replace('\0', " ");
    LAST_ERR.with(|e| *e.borrow_mut() = CString::new(s).unwrap_or_default());
}

fn read(p: &Path) -> Result<String, String> {
    std::fs::read_to_string(p).map_err(|e| format!("{}: {e}", p.display()))
}

/// Loads <dir>/map/<map>.grid.json, factions/*.json (sorted), events|cues/<day>.json, anims/manifest.json,
/// scoring/weights.json.
pub fn load_bundle(dir: &Path, map: &str, day: &str) -> Result<Bundle, String> {
    let mut fpaths: Vec<_> = std::fs::read_dir(dir.join("factions"))
        .map_err(|e| format!("factions dir: {e}"))?
        .filter_map(|e| e.ok().map(|e| e.path()))
        .filter(|p| p.extension().is_some_and(|x| x == "json"))
        .collect();
    fpaths.sort();
    let factions: Vec<String> = fpaths.iter().map(|p| read(p)).collect::<Result<_, _>>()?;
    let frefs: Vec<&str> = factions.iter().map(|s| s.as_str()).collect();
    Bundle::from_strs(
        &read(&dir.join("map").join(format!("{map}.grid.json")))?,
        &frefs,
        &read(&dir.join("events").join(format!("{day}.json")))?,
        &read(&dir.join("cues").join(format!("{day}.json")))?,
        &read(&dir.join("anims/manifest.json"))?,
        &read(&dir.join("scoring/weights.json"))?,
    )
}

pub fn load_bundle_dir(dir: &Path) -> Result<Bundle, String> {
    load_bundle(dir, "block01", "day01")
}

/// Config: "" / "{}" = data compiled into the DLL; {"data_dir": "...", "map": "block01", "day": "day01"} = load from disk.
pub fn bundle_from_config(cfg: &str) -> Result<Bundle, String> {
    if cfg.trim().is_empty() {
        return Ok(Bundle::embedded());
    }
    let v: serde_json::Value = serde_json::from_str(cfg).map_err(|e| format!("config: {e}"))?;
    match v.get("data_dir").and_then(|d| d.as_str()) {
        None => Ok(Bundle::embedded()),
        Some(d) => {
            let s = |k: &str, def: &'static str| {
                v.get(k).and_then(|x| x.as_str()).unwrap_or(def).to_string()
            };
            load_bundle(Path::new(d), &s("map", "block01"), &s("day", "day01"))
        }
    }
}

/// `"g2": true` in the create config turns on the G2 T-60 s marker prompt (OUT_G2_PROMPT).
pub fn g2_from_config(cfg: &str) -> bool {
    serde_json::from_str::<serde_json::Value>(cfg)
        .ok()
        .and_then(|v| v.get("g2").and_then(|g| g.as_bool()))
        .unwrap_or(false)
}

fn guard<T>(fail: T, f: impl FnOnce() -> T) -> T {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(v) => v,
        Err(_) => {
            set_err("panic inside stringer_sim");
            fail
        }
    }
}

unsafe fn sim_mut<'a>(h: *mut c_void) -> Option<&'a mut Sim> {
    (h as *mut Sim).as_mut()
}

#[no_mangle]
pub extern "C" fn stringer_version() -> u32 {
    ABI_VERSION
}

#[no_mangle]
pub extern "C" fn stringer_last_error() -> *const c_char {
    LAST_ERR.with(|e| e.borrow().as_ptr())
}

/// # Safety
/// `config_json` is null or a NUL-terminated UTF-8 string.
#[no_mangle]
pub unsafe extern "C" fn stringer_create(config_json: *const c_char, seed: u64) -> *mut c_void {
    guard(std::ptr::null_mut(), || {
        let cfg = if config_json.is_null() {
            String::new()
        } else {
            match CStr::from_ptr(config_json).to_str() {
                Ok(s) => s.to_string(),
                Err(_) => {
                    set_err("config_json is not UTF-8");
                    return std::ptr::null_mut();
                }
            }
        };
        match bundle_from_config(&cfg).and_then(|b| Sim::new(&b, seed)) {
            Ok(mut sim) => {
                sim.set_g2_prompt(g2_from_config(&cfg));
                Box::into_raw(Box::new(sim)) as *mut c_void
            }
            Err(e) => {
                set_err(e);
                std::ptr::null_mut()
            }
        }
    })
}

/// Returns OK, DAY_OVER (out still filled), or a negative error.
/// # Safety
/// `h` from stringer_create; `input`/`out` valid for one struct each.
#[no_mangle]
pub unsafe extern "C" fn stringer_step(
    h: *mut c_void,
    input: *const InputFrame,
    out: *mut StepOut,
) -> c_int {
    guard(ERR_PANIC, || {
        let (Some(sim), Some(inp), Some(o)) = (sim_mut(h), input.as_ref(), out.as_mut()) else {
            set_err("null argument");
            return ERR_NULL;
        };
        match sim.step(inp) {
            Ok(s) => {
                *o = s;
                if s.flags & OUT_DAY_OVER != 0 {
                    DAY_OVER
                } else {
                    OK
                }
            }
            Err(StepError::TickMismatch { expected, got }) => {
                set_err(format!("tick mismatch: expected {expected}, got {got}"));
                ERR_TICK
            }
        }
    })
}

/// Writes min(cap, n) poses; returns n (total agents) or a negative error.
/// # Safety
/// `buf` valid for `cap` AgentPose.
#[no_mangle]
pub unsafe extern "C" fn stringer_poses(h: *mut c_void, buf: *mut AgentPose, cap: c_int) -> c_int {
    guard(ERR_PANIC, || {
        let Some(sim) = sim_mut(h) else {
            set_err("null handle");
            return ERR_NULL;
        };
        if buf.is_null() || cap <= 0 {
            return sim.agents().len() as c_int;
        }
        let slice = std::slice::from_raw_parts_mut(buf, cap as usize);
        sim.poses(slice) as c_int
    })
}

/// # Safety
/// `out` valid for one ShotResult.
#[no_mangle]
pub unsafe extern "C" fn stringer_shot(
    h: *mut c_void,
    shot_id: u32,
    out: *mut ShotResult,
) -> c_int {
    guard(ERR_PANIC, || {
        let (Some(sim), Some(o)) = (sim_mut(h), out.as_mut()) else {
            set_err("null argument");
            return ERR_NULL;
        };
        match sim.shot(shot_id) {
            Some(s) => {
                *o = *s;
                OK
            }
            None => {
                set_err(format!("no shot {shot_id}"));
                ERR_NO_SHOT
            }
        }
    })
}

/// Writes "<kind>\t<line id>" (UTF-8, NUL-terminated) for a StepOut cue into `buf`; returns its length without the
/// NUL, ERR_NO_CUE for an unknown cue, ERR_BUF if `cap` is too small.
/// # Safety
/// `h` from stringer_create; `buf` valid for `cap` bytes.
#[no_mangle]
pub unsafe extern "C" fn stringer_cue_line(
    h: *mut c_void,
    cue_id: u16,
    cue_arg: u16,
    buf: *mut c_char,
    cap: c_int,
) -> c_int {
    guard(ERR_PANIC, || {
        let Some(sim) = sim_mut(h) else {
            set_err("null argument");
            return ERR_NULL;
        };
        if buf.is_null() || cap <= 0 {
            set_err("null buffer");
            return ERR_NULL;
        }
        let Some((kind, line)) = sim.cue_line(cue_id, cue_arg) else {
            set_err(format!("no cue {cue_id}/{cue_arg}"));
            return ERR_NO_CUE;
        };
        let text = format!("{kind}\t{line}");
        if text.len() + 1 > cap as usize {
            set_err(format!("cue line needs {} bytes", text.len() + 1));
            return ERR_BUF;
        }
        std::ptr::copy_nonoverlapping(text.as_ptr(), buf as *mut u8, text.len());
        *buf.add(text.len()) = 0;
        text.len() as c_int
    })
}

/// # Safety
/// `h` from stringer_create or null (returns 0).
#[no_mangle]
pub unsafe extern "C" fn stringer_hash(h: *mut c_void) -> u64 {
    guard(0, || sim_mut(h).map(|s| s.hash()).unwrap_or(0))
}

/// # Safety
/// `h` from stringer_create, not used afterwards. Null is a no-op.
#[no_mangle]
pub unsafe extern "C" fn stringer_destroy(h: *mut c_void) {
    guard((), || {
        if !h.is_null() {
            drop(Box::from_raw(h as *mut Sim));
        }
    })
}

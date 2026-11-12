//! ABI v3 structs. Must match sim/include/stringer_abi.h byte for byte (see stringer_ffi/tests/abi_layout.rs).

pub const ABI_VERSION: u32 = 4;
pub const MAX_AGENTS: usize = 64;
pub const ROLL_FRAMES: u8 = 36;
pub const TICK_HZ: u32 = 30;
pub const NO_SHOT: u32 = u32::MAX;

pub const POSTURE_STAND: u8 = 0;
pub const POSTURE_CROUCH: u8 = 1;
pub const POSTURE_PRONE: u8 = 2;

pub const FLOOR_NONE: u8 = 0;
pub const FLOOR_UP: u8 = 1;
pub const FLOOR_DOWN: u8 = 2;
pub const FLOOR_EXTRACT: u8 = 3;
/// G2 position marker: no effect on the world; the bench scores the player's position at the press.
pub const FLOOR_MARK: u8 = 4;

pub const HIDE_BAG: u8 = 0;
pub const HIDE_BOOT: u8 = 1;
pub const HIDE_DECOY: u8 = 2;

pub const OUT_SHOT_TAKEN: u32 = 1 << 0;
pub const OUT_SEARCHING: u32 = 1 << 1;
pub const OUT_HIT: u32 = 1 << 2;
pub const OUT_DAY_OVER: u32 = 1 << 3;
pub const OUT_FILM_LOST: u32 = 1 << 4;
pub const OUT_GUNFIRE: u32 = 1 << 5;
pub const OUT_WINDOW: u32 = 1 << 6;
pub const OUT_EXTRACTED: u32 = 1 << 7;
pub const OUT_DETAINED_NOW: u32 = 1 << 8;
/// G2 mode only (config "g2": true): the T-60 s marker prompt is open (G2_MARK_WINDOW_S long).
pub const OUT_G2_PROMPT: u32 = 1 << 9;
/// How long the G2 marker prompt stays open, seconds.
pub const G2_MARK_WINDOW_S: u32 = 5;

pub const AGENT_ACTIVE: u8 = 1 << 0;
pub const AGENT_DETAINEE: u8 = 1 << 1;
pub const AGENT_ARMED: u8 = 1 << 2;
pub const AGENT_FIRING: u8 = 1 << 3;
pub const AGENT_VEHICLE: u8 = 1 << 4;

pub const SHOT_LOST: u8 = 1 << 0;

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct InputFrame {
    pub tick: u32,
    /// Move intent per-mille, camera-relative: +x strafe right, +y forward.
    pub move_x: i32,
    pub move_y: i32,
    pub yaw_md: i32,
    pub pitch_md: i32,
    pub focal_mm: i32,
    pub focus_cm: i32,
    pub aperture_x10: i32,
    pub shutter_denom: i32,
    pub iso: i32,
    pub posture: u8,
    pub shutter_press: u8,
    pub floor_action: u8,
    pub hide_spot: u8,
    /// v2: camera roll about the view axis, + = clockwise as seen from behind the camera.
    pub roll_md: i32,
}

impl InputFrame {
    pub fn idle(tick: u32) -> Self {
        InputFrame {
            tick,
            focal_mm: 50,
            focus_cm: 1000,
            aperture_x10: 110,
            shutter_denom: 250,
            iso: 100,
            ..Default::default()
        }
    }
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct StepOut {
    pub hash: u64,
    pub tick: u32,
    pub flags: u32,
    pub player_x: i32,
    pub player_y: i32,
    pub player_z: i32,
    pub player_yaw_md: i32,
    pub player_pitch_md: i32,
    pub detection_pm: u32,
    pub last_shot_id: u32,
    pub agent_count: u16,
    pub cue_id: u16,
    pub cue_arg: u16,
    pub stage: u8,
    pub player_level: u8,
    pub player_posture: u8,
    pub frames_left: u8,
    pub hide_spot: u8,
    pub reserved0: u8,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct AgentPose {
    pub id: u16,
    pub faction: u8,
    pub group: u8,
    pub x: i32,
    pub y: i32,
    pub z: i32,
    pub yaw_md: i32,
    pub vx_cm_s: i16,
    pub vy_cm_s: i16,
    pub anim: u16,
    pub state: u8,
    pub flags: u8,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct ShotResult {
    pub shot_id: u32,
    pub tick: u32,
    pub cam_x: i32,
    pub cam_y: i32,
    pub cam_z: i32,
    pub yaw_md: i32,
    pub pitch_md: i32,
    pub focal_mm: i32,
    pub focus_cm: i32,
    pub aperture_x10: i32,
    pub shutter_denom: i32,
    pub iso: i32,
    pub score: i32,
    pub subject_pm: i32,
    pub face_pm: i32,
    pub timing_pm: i32,
    pub focus_pm: i32,
    pub blur_pm: i32,
    pub exposure_pm: i32,
    pub horizon_pm: i32,
    pub subjects_visible: u16,
    pub primary_agent: u16,
    pub stage: u8,
    pub level: u8,
    pub flags: u8,
    pub posture: u8,
    /// v3: handheld-shake smear on the negative, µm (the scorer's value; UE renders exactly this).
    pub shake_um: i32,
    /// v3: camera yaw rate the scorer used for pan blur, milli-deg/s (UE pans the exposure at this rate).
    pub yaw_rate_md_s: i32,
    /// v4: closeness to the main subject by distance alone, per-mille (H2).
    pub proximity_pm: i32,
}

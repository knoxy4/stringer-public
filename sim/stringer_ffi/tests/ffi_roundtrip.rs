use std::ffi::{CStr, CString};
use stringer_core::*;
use stringer_sim::*;

#[test]
fn ffi_matches_direct_sim() {
    unsafe {
        assert_eq!(stringer_version(), ABI_VERSION);
        let h = stringer_create(std::ptr::null(), 42);
        assert!(!h.is_null());
        let mut direct = Sim::new(&Bundle::embedded(), 42).unwrap();
        assert_eq!(stringer_hash(h), direct.hash());
        let mut out = StepOut::default();
        for t in 0..600u32 {
            let mut f = InputFrame::idle(t);
            f.move_y = if t < 300 { 1000 } else { 0 };
            f.yaw_md = 5000;
            f.shutter_press = (t % 60 == 0) as u8;
            assert_eq!(stringer_step(h, &f, &mut out), OK);
            let d = direct.step(&f).unwrap();
            assert_eq!(out, d);
        }
        assert_eq!(out.last_shot_id, 9);
        let mut poses = vec![AgentPose::default(); 64];
        let n = stringer_poses(h, poses.as_mut_ptr(), 64);
        assert_eq!(n as usize, direct.agents().len());
        let mut sr = ShotResult::default();
        assert_eq!(stringer_shot(h, 3, &mut sr), OK);
        assert_eq!(&sr, direct.shot(3).unwrap());
        assert_eq!(stringer_shot(h, 99, &mut sr), ERR_NO_SHOT);
        let bad = InputFrame::idle(12345);
        assert_eq!(stringer_step(h, &bad, &mut out), ERR_TICK);
        let msg = CStr::from_ptr(stringer_last_error()).to_str().unwrap();
        assert!(msg.contains("tick mismatch"), "{msg}");
        assert_eq!(stringer_step(h, std::ptr::null(), &mut out), ERR_NULL);
        stringer_destroy(h);
    }
}

#[test]
fn create_errors_and_data_dir() {
    unsafe {
        let bad = CString::new("{not json").unwrap();
        assert!(stringer_create(bad.as_ptr(), 1).is_null());
        assert!(CStr::from_ptr(stringer_last_error())
            .to_str()
            .unwrap()
            .contains("config"));
        let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data").replace('\\', "/");
        let cfg = CString::new(format!("{{\"data_dir\":\"{dir}\"}}")).unwrap();
        let h = stringer_create(cfg.as_ptr(), 7);
        assert!(!h.is_null(), "{:?}", CStr::from_ptr(stringer_last_error()));
        let e = stringer_create(CString::new("{}").unwrap().as_ptr(), 7);
        assert_eq!(
            stringer_hash(h),
            stringer_hash(e),
            "disk data == embedded data"
        );
        stringer_destroy(h);
        stringer_destroy(e);
        stringer_destroy(std::ptr::null_mut());
    }
}

#[test]
fn cue_line_export_writes_kind_tab_line() {
    use std::ffi::CStr;
    use std::os::raw::c_char;
    unsafe {
        let h = stringer_create(std::ptr::null(), 1);
        assert!(!h.is_null());
        let mut buf = [0 as c_char; 64];
        let n = stringer_cue_line(h, 1, 0, buf.as_mut_ptr(), buf.len() as i32);
        assert!(n > 0, "rc {n}");
        let s = CStr::from_ptr(buf.as_ptr()).to_str().unwrap();
        assert_eq!(s.len(), n as usize);
        assert!(s.starts_with("radio\t"), "{s}");
        assert_eq!(
            stringer_cue_line(h, 999, 0, buf.as_mut_ptr(), 64),
            ERR_NO_CUE
        );
        assert_eq!(stringer_cue_line(h, 1, 0, buf.as_mut_ptr(), 3), ERR_BUF);
        stringer_destroy(h);
    }
}

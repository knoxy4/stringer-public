use std::fs::File;
use std::io::{BufReader, BufWriter, Write};
use std::process::ExitCode;
use stringer_bench::cuebot::{cuebot_probe, cuebot_run, oracle_probe, Probe};
use stringer_bench::*;
use stringer_core::Sim;

const USAGE: &str = "stringer_bench <cmd> [opts]
  run    --seed N [--ticks T] [--out timeline.jsonl] [--log-out input.jsonl]   idle player
  oracle --seed N [--ticks T] [--out timeline.jsonl] [--log-out input.jsonl]   regression driver (reads the site)
  cuebot --seed N | --seeds A-B [--no-radio] [--full] [--out ..] [--log-out ..] player model (cues + LOS only):
         where it stood at T-60 s vs the good-frame zone; --seeds prints the G2 hit rate; --full plays the day
  replay --log input.jsonl [--out timeline.jsonl]                               verify hash + shots
  golden --check | --write                                                      seeds 1-10 fixtures
  info   --seed N                                                               per-seed schedule
  g2     --log input.jsonl [--log ..]                                           score G2 markers (FLOOR_MARK press
         inside the T-60 s prompt window) against the good-frame zone
common: --data DIR (default: data compiled into the binary)";

fn opt<'a>(args: &'a [String], k: &str) -> Option<&'a str> {
    args.iter()
        .position(|a| a == k)
        .and_then(|i| args.get(i + 1))
        .map(|s| s.as_str())
}

fn print_probe(who: &str, p: &Probe) {
    println!(
        "{who} seed {:>2} site {:<14} T-60s tick {:>5}: level {} pos ({:>5},{:>5}) {:>5} cm from site -> {}  guess {} @{}",
        p.seed,
        p.site,
        p.tick,
        p.level,
        p.pos[0],
        p.pos[1],
        p.dist_cm,
        if p.in_zone { "IN ZONE" } else { "miss" },
        p.guess.as_deref().unwrap_or("-"),
        p.guess_tick.map_or("-".to_string(), |t| format!("{}s", t / 30)),
    );
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match go(&args) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {e}");
            ExitCode::FAILURE
        }
    }
}

fn go(args: &[String]) -> Result<(), String> {
    let cmd = args.first().map(|s| s.as_str()).unwrap_or("");
    let bundle = match opt(args, "--data") {
        Some(d) => ffi::load_bundle_dir(std::path::Path::new(d))?,
        None => stringer_core::Bundle::embedded(),
    };
    let seed = || {
        opt(args, "--seed")
            .ok_or("--seed required")?
            .parse::<u64>()
            .map_err(|e| e.to_string())
    };
    let ticks = opt(args, "--ticks")
        .map(|t| t.parse::<u32>().map_err(|e| e.to_string()))
        .transpose()?
        .unwrap_or(u32::MAX);
    let mut tl = opt(args, "--out")
        .map(|p| File::create(p).map(BufWriter::new))
        .transpose()
        .map_err(|e| e.to_string())?;
    let tlw = tl.as_mut().map(|w| w as &mut dyn Write);
    match cmd {
        "cuebot" if opt(args, "--seeds").is_some() => {
            let spec = opt(args, "--seeds").unwrap();
            let (a, b) = spec.split_once('-').ok_or("--seeds A-B")?;
            let (a, b) = (
                a.parse::<u64>().map_err(|e| e.to_string())?,
                b.parse::<u64>().map_err(|e| e.to_string())?,
            );
            let radio = !args.iter().any(|x| x == "--no-radio");
            let (mut hit, mut ohit, mut n) = (0, 0, 0);
            for s in a..=b {
                let p = cuebot_probe(&bundle, s, radio)?;
                let o = oracle_probe(&bundle, s)?;
                print_probe("cuebot", &p);
                hit += p.in_zone as u32;
                ohit += o.in_zone as u32;
                n += 1;
            }
            println!(
                "G2 baseline seeds {a}-{b} ({}): cuebot {hit}/{n} in zone at T-60s; oracle {ohit}/{n}",
                if radio { "radio + LOS" } else { "no site radio, LOS only" }
            );
        }
        "cuebot" if !args.iter().any(|x| x == "--full") => {
            let s = seed()?;
            let radio = !args.iter().any(|x| x == "--no-radio");
            print_probe("cuebot", &cuebot_probe(&bundle, s, radio)?);
            print_probe("oracle", &oracle_probe(&bundle, s)?);
        }
        "run" | "oracle" | "cuebot" => {
            let seed = seed()?;
            let r = match cmd {
                "run" => idle_run(&bundle, seed, ticks, tlw)?,
                "oracle" => oracle_run(&bundle, seed, ticks, tlw)?,
                _ => {
                    let radio = !args.iter().any(|x| x == "--no-radio");
                    cuebot_run(&bundle, seed, radio, ticks, tlw)?.0
                }
            };
            if let Some(p) = opt(args, "--log-out") {
                let mut w = BufWriter::new(File::create(p).map_err(|e| e.to_string())?);
                write_log(&mut w, &r).map_err(|e| e.to_string())?;
            }
            let best = r.shots.iter().map(|s| s.score).max().unwrap_or(0);
            println!(
                "seed {seed} ticks {} final_hash {:016x} shots {} best_score {best} flags {:#x}",
                r.ticks,
                r.final_hash,
                r.shots.len(),
                r.last_out.flags
            );
        }
        "g2" => {
            let logs: Vec<&str> = args
                .windows(2)
                .filter(|w| w[0] == "--log")
                .map(|w| w[1].as_str())
                .collect();
            if logs.is_empty() {
                return Err("g2: --log required (repeat for each seed)".into());
            }
            let mut hit = 0;
            for p in &logs {
                let log = read_log(&mut BufReader::new(
                    File::open(p).map_err(|e| format!("{p}: {e}"))?,
                ))?;
                let m = stringer_bench::g2::score_log(&bundle, &log)?;
                hit += m.in_zone as u32;
                println!(
                    "g2 seed {} site {:<14} prompt t={}s mark t={}s{} level {} pos ({},{}) {} cm from site -> {}",
                    m.seed,
                    m.site,
                    m.prompt_tick / 30,
                    m.mark_tick / 30,
                    if m.auto { " (auto: no press)" } else { "" },
                    m.level,
                    m.pos[0],
                    m.pos[1],
                    m.dist_cm,
                    if m.in_zone { "IN ZONE" } else { "miss" }
                );
            }
            println!(
                "G2: {hit}/{} markers in the good-frame zone (GATES.md G2 passes at >= 3 of 5)",
                logs.len()
            );
        }
        "replay" => {
            let p = opt(args, "--log").ok_or("--log required")?;
            let log = read_log(&mut BufReader::new(
                File::open(p).map_err(|e| e.to_string())?,
            ))?;
            let r = replay(&bundle, &log)?;
            if let Some(w) = tl.as_mut() {
                let mut sim = Sim::new(&bundle, log.seed)?;
                let mut it = log.frames.iter();
                run(
                    &mut sim,
                    log.seed,
                    u32::MAX,
                    |_, _| it.next().copied(),
                    Some(w),
                )?;
            }
            let verified = if log.expect_hash.is_some() {
                "verified"
            } else {
                "no footer, not verified"
            };
            println!(
                "replay seed {} ticks {} final_hash {:016x} shots {} ({verified})",
                log.seed,
                r.ticks,
                r.final_hash,
                r.shots.len()
            );
        }
        "golden" => {
            if args.iter().any(|a| a == "--write") {
                let g = golden_all(&bundle)?;
                std::fs::write(
                    golden_path(),
                    serde_json::to_string_pretty(&g).unwrap() + "\n",
                )
                .map_err(|e| e.to_string())?;
                println!("wrote {}", golden_path().display());
            } else {
                golden_check(&bundle)?;
                println!("golden ok (seeds 1-10)");
            }
        }
        "info" => {
            let sim = Sim::new(&bundle, seed()?)?;
            let s = sim.schedule();
            println!(
                "site {} jitter {}s window {:?}",
                s.site_name, s.jitter_s, s.window
            );
            for (k, t) in s.stage_ids.iter().zip(&s.stage_ticks) {
                println!("  stage {k:<11} t={:>4}s", *t / 30);
            }
            for ((k, t), a) in s.cue_ids.iter().zip(&s.cue_ticks).zip(&s.cue_args) {
                println!("  cue   {k:<17} t={:>4}s arg {a}", *t / 30);
            }
        }
        _ => return Err(USAGE.into()),
    }
    if let Some(mut w) = tl {
        w.flush().map_err(|e| e.to_string())?;
    }
    Ok(())
}

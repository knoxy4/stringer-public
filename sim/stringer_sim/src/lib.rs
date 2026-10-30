//! stringer_sim: deterministic 30 Hz witness simulation. Pure core: no I/O, no clock, no threads,
//! integer state only (cm, milli-degrees, ticks). Crate lib name is `stringer_core`.
#![forbid(unsafe_code)]
#![deny(clippy::disallowed_types, clippy::disallowed_methods)]

pub mod abi;
pub mod data;
pub mod rng;
pub mod sim;
pub mod world;

pub use abi::*;
pub use data::Bundle;
pub use sim::{Agent, Player, Schedule, Sim, StepError};
pub use stringer_score as score;

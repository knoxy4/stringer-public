//! splitmix64, one named stream per subsystem.

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SplitMix64(pub u64);

pub fn fnv1a(bytes: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    for b in bytes {
        h ^= *b as u64;
        h = h.wrapping_mul(0x0000_0100_0000_01b3);
    }
    h
}

impl SplitMix64 {
    pub fn derive(seed: u64, name: &str) -> Self {
        let mut s = SplitMix64(seed ^ fnv1a(name.as_bytes()));
        SplitMix64(s.next_u64())
    }
    pub fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    /// Uniform in [0, n).
    pub fn below(&mut self, n: u32) -> u32 {
        (((self.next_u64() >> 32) * n as u64) >> 32) as u32
    }
    /// Uniform in [lo, hi].
    pub fn range(&mut self, lo: i32, hi: i32) -> i32 {
        if hi <= lo {
            return lo;
        }
        lo + self.below((hi - lo + 1) as u32) as i32
    }
    /// True with probability ppm / 1_000_000.
    pub fn chance_ppm(&mut self, ppm: u32) -> bool {
        self.below(1_000_000) < ppm
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Streams {
    pub events: SplitMix64,
    pub cues: SplitMix64,
    pub spawn: SplitMix64,
    pub ai: SplitMix64,
    pub crowd: SplitMix64,
    pub gunfire: SplitMix64,
    pub fail: SplitMix64,
}

impl Streams {
    pub fn new(seed: u64) -> Self {
        Streams {
            events: SplitMix64::derive(seed, "events"),
            cues: SplitMix64::derive(seed, "cues"),
            spawn: SplitMix64::derive(seed, "spawn"),
            ai: SplitMix64::derive(seed, "ai"),
            crowd: SplitMix64::derive(seed, "crowd"),
            gunfire: SplitMix64::derive(seed, "gunfire"),
            fail: SplitMix64::derive(seed, "fail"),
        }
    }
    pub fn all(&self) -> [u64; 7] {
        [
            self.events.0,
            self.cues.0,
            self.spawn.0,
            self.ai.0,
            self.crowd.0,
            self.gunfire.0,
            self.fail.0,
        ]
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn splitmix_reference() {
        // Reference values for seed 0 (Vigna's splitmix64.c).
        let mut r = SplitMix64(0);
        assert_eq!(r.next_u64(), 0xe220a8397b1dcdaf);
        assert_eq!(r.next_u64(), 0x6e789e6aa1b965f4);
        let mut a = SplitMix64::derive(7, "ai");
        let mut b = SplitMix64::derive(7, "crowd");
        assert_ne!(a.next_u64(), b.next_u64());
        for _ in 0..1000 {
            assert!(a.below(4) < 4);
        }
    }
}

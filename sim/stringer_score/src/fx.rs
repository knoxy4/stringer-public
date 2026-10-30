//! Integer trig and roots. Angles in milli-degrees, unit vectors scaled by `ONE` (2^16).
//! Shared by sim and scorer so neither touches libm (libm differs across MSVC/glibc).

pub const ONE: i64 = 1 << 16;

const SIN_DEG: [i32; 91] = [
    0, 1144, 2287, 3430, 4572, 5712, 6850, 7987, 9121, 10252, 11380, 12505, 13626, 14742, 15855,
    16962, 18064, 19161, 20252, 21336, 22415, 23486, 24550, 25607, 26656, 27697, 28729, 29753,
    30767, 31772, 32768, 33754, 34729, 35693, 36647, 37590, 38521, 39441, 40348, 41243, 42126,
    42995, 43852, 44695, 45525, 46341, 47143, 47930, 48703, 49461, 50203, 50931, 51643, 52339,
    53020, 53684, 54332, 54963, 55578, 56175, 56756, 57319, 57865, 58393, 58903, 59396, 59870,
    60326, 60764, 61183, 61584, 61966, 62328, 62672, 62997, 63303, 63589, 63856, 64104, 64332,
    64540, 64729, 64898, 65048, 65177, 65287, 65376, 65446, 65496, 65526, 65536,
];

// atan(2^-i) in micro-degrees.
const ATAN_UDEG: [i64; 24] = [
    45000000, 26565051, 14036243, 7125016, 3576334, 1789911, 895174, 447614, 223811, 111906, 55953,
    27976, 13988, 6994, 3497, 1749, 874, 437, 219, 109, 55, 27, 14, 7,
];

fn sin_q(r: i32) -> i32 {
    let d = (r / 1000) as usize;
    if d >= 90 {
        return SIN_DEG[90];
    }
    let f = r % 1000;
    SIN_DEG[d] + (SIN_DEG[d + 1] - SIN_DEG[d]) * f / 1000
}

pub fn sin_md(md: i32) -> i32 {
    let a = md.rem_euclid(360_000);
    let r = a % 90_000;
    match a / 90_000 {
        0 => sin_q(r),
        1 => sin_q(90_000 - r),
        2 => -sin_q(r),
        _ => -sin_q(90_000 - r),
    }
}

pub fn cos_md(md: i32) -> i32 {
    sin_md(md.rem_euclid(360_000) + 90_000)
}

/// atan2 in milli-degrees, range (-180000, 180000]. CORDIC vectoring.
pub fn atan2_md(y: i64, x: i64) -> i32 {
    if x == 0 && y == 0 {
        return 0;
    }
    let (mut x, mut y, mut ang) = if x < 0 {
        (-x, -y, 180_000_000i64)
    } else {
        (x, y, 0)
    };
    let m = x.unsigned_abs().max(y.unsigned_abs());
    let sh = m.leading_zeros() as i32 - 34; // normalise magnitude to ~2^29..2^30
    if sh > 0 {
        x <<= sh;
        y <<= sh;
    } else if sh < 0 {
        x >>= -sh;
        y >>= -sh;
    }
    for (i, a) in ATAN_UDEG.iter().enumerate() {
        let (xs, ys) = (x >> i, y >> i);
        if y > 0 {
            x += ys;
            y -= xs;
            ang += a;
        } else {
            x -= ys;
            y += xs;
            ang -= a;
        }
    }
    let mut md = (ang + if ang >= 0 { 500 } else { -500 }) / 1000;
    if md > 180_000 {
        md -= 360_000;
    }
    if md <= -180_000 {
        md += 360_000;
    }
    md as i32
}

pub fn isqrt(n: u128) -> u128 {
    if n < 2 {
        return n;
    }
    let mut x = 1u128 << ((128 - n.leading_zeros()).div_ceil(2));
    loop {
        let y = (x + n / x) / 2;
        if y >= x {
            return x;
        }
        x = y;
    }
}

pub fn len2(dx: i64, dy: i64) -> i64 {
    isqrt((dx as i128 * dx as i128 + dy as i128 * dy as i128) as u128) as i64
}

pub fn len3(dx: i64, dy: i64, dz: i64) -> i64 {
    let s = dx as i128 * dx as i128 + dy as i128 * dy as i128 + dz as i128 * dz as i128;
    isqrt(s as u128) as i64
}

/// log2(x) in milli-units (x > 0).
pub fn log2_milli(x: u64) -> i64 {
    if x == 0 {
        return i64::MIN / 2;
    }
    let ip = 63 - x.leading_zeros() as i64;
    // mantissa in [1,2) as Q32
    let mut m: u128 = ((x as u128) << 32) >> ip;
    let mut frac: i64 = 0;
    for _ in 0..12 {
        m = (m * m) >> 32;
        frac <<= 1;
        if m >= (2u128 << 32) {
            m >>= 1;
            frac |= 1;
        }
    }
    ip * 1000 + frac * 1000 / 4096
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn trig_sane() {
        assert_eq!(sin_md(0), 0);
        assert_eq!(sin_md(90_000), 65536);
        assert_eq!(cos_md(180_000), -65536);
        assert_eq!(sin_md(-90_000), -65536);
        assert!((sin_md(30_000) - 32768).abs() <= 1);
        for &(y, x, want) in &[
            (1, 1, 45_000),
            (1, 0, 90_000),
            (0, -1, 180_000),
            (-1, -1, -135_000),
            (577, 1000, 29_987),
        ] {
            assert!(
                (atan2_md(y, x) - want).abs() <= 2,
                "{y} {x} {}",
                atan2_md(y, x)
            );
        }
        assert_eq!(isqrt(1_000_000), 1000);
        assert_eq!(isqrt(999_999), 999);
        assert_eq!(log2_milli(1024), 10_000);
        assert!((log2_milli(3) - 1585).abs() <= 2);
    }
}

//! 2.5D grid world: building footprints + heights, floor graph, integer LOS, coarse nav.

use crate::data::MapData;
use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap};

#[derive(Clone, Debug)]
pub struct Level {
    pub id: u8,
    pub building: u8,
    pub z_cm: i32,
}

#[derive(Clone, Debug)]
pub struct Link {
    pub a: u8,
    pub b: u8,
    pub a_pos: [i32; 2],
    pub b_pos: [i32; 2],
}

/// A LOS endpoint. `inside`: building whose interior floor it stands on (its cells are see-through,
/// i.e. windows everywhere). `roof`: building whose roof it stands on (its cells gain the parapet).
#[derive(Clone, Copy, Debug, Default)]
pub struct Eye {
    pub p: [i32; 3],
    pub inside: u8,
    pub roof: u8,
}

const NAV: i32 = 2; // nav cell = 2x2 grid cells (1 m)

#[derive(Clone, Debug)]
pub struct World {
    pub cell_cm: i32,
    pub w: i32,
    pub h: i32,
    pub parapet_cm: i32,
    bid: Vec<u8>,
    pub bheight: Vec<i32>,
    pub levels: Vec<Level>,
    pub links: Vec<Link>,
    pub zones: BTreeMap<String, [i32; 2]>,
    /// [x, y, radius_cm] of each thing people walk round.
    pub props: Vec<[i32; 3]>,
    nav_w: i32,
    nav_h: i32,
    nav_ok: Vec<bool>,
}

impl World {
    pub fn from_data(m: &MapData) -> Result<World, String> {
        let (w, h, c) = (m.size_cells[0], m.size_cells[1], m.cell_cm);
        if w <= 0 || h <= 0 || c <= 0 || w % NAV != 0 || h % NAV != 0 {
            return Err("map: bad size".into());
        }
        let mut bid = vec![0u8; (w * h) as usize];
        let mut bheight = vec![0i32; 256];
        for b in &m.buildings {
            if b.id == 0 || b.rect_cm.iter().any(|v| v % c != 0) {
                return Err(format!("map: building {} bad id/rect", b.name));
            }
            bheight[b.id as usize] = b.height_cm;
            let [x0, y0, x1, y1] = b.rect_cm.map(|v| v / c);
            for y in y0.max(0)..y1.min(h) {
                for x in x0.max(0)..x1.min(w) {
                    bid[(y * w + x) as usize] = b.id;
                }
            }
        }
        let levels: Vec<Level> = m
            .levels
            .iter()
            .map(|l| Level {
                id: l.id,
                building: l.building,
                z_cm: l.z_cm,
            })
            .collect();
        for (i, l) in levels.iter().enumerate() {
            if l.id as usize != i {
                return Err("map: level ids must be 0..n in order".into());
            }
        }
        let links: Vec<Link> = m
            .links
            .iter()
            .map(|l| Link {
                a: l.a,
                b: l.b,
                a_pos: l.a_pos,
                b_pos: l.b_pos,
            })
            .collect();
        let (nav_w, nav_h) = (w / NAV, h / NAV);
        let mut nav_ok = vec![false; (nav_w * nav_h) as usize];
        for ny in 0..nav_h {
            for nx in 0..nav_w {
                let mut ok = true;
                for dy in 0..NAV {
                    for dx in 0..NAV {
                        ok &= bid[((ny * NAV + dy) * w + nx * NAV + dx) as usize] == 0;
                    }
                }
                nav_ok[(ny * nav_w + nx) as usize] = ok;
            }
        }
        let world = World {
            cell_cm: c,
            w,
            h,
            parapet_cm: m.parapet_cm,
            bid,
            bheight,
            levels,
            links,
            zones: m.zones.clone(),
            props: m
                .props
                .iter()
                .map(|p| [p.pos[0], p.pos[1], p.radius_cm])
                .collect(),
            nav_w,
            nav_h,
            nav_ok,
        };
        for l in &world.links {
            if l.a as usize >= world.levels.len()
                || l.b as usize >= world.levels.len()
                || l.a >= l.b
            {
                return Err("map: link levels invalid (need a < b)".into());
            }
            if !world.walkable(l.a, l.a_pos[0], l.a_pos[1])
                || !world.walkable(l.b, l.b_pos[0], l.b_pos[1])
            {
                return Err(format!("map: link {}->{} endpoint not walkable", l.a, l.b));
            }
        }
        for s in m.streets.iter().chain(m.courtyards.iter()) {
            let [x0, y0, x1, y1] = s.rect_cm;
            for (x, y) in [(x0, y0), (x1 - 1, y1 - 1), ((x0 + x1) / 2, (y0 + y1) / 2)] {
                if world.bid_at(x, y) != 0 {
                    return Err(format!("map: open area {} overlaps a building", s.name));
                }
            }
        }
        for (n, p) in &world.zones {
            if !world.walkable(0, p[0], p[1]) {
                return Err(format!("map: zone {n} not on open ground"));
            }
        }
        Ok(world)
    }

    pub fn size_cm(&self) -> [i32; 2] {
        [self.w * self.cell_cm, self.h * self.cell_cm]
    }

    fn cell(&self, x: i32, y: i32) -> (i32, i32) {
        (x.div_euclid(self.cell_cm), y.div_euclid(self.cell_cm))
    }

    fn bid_cell(&self, cx: i32, cy: i32) -> u8 {
        if cx < 0 || cy < 0 || cx >= self.w || cy >= self.h {
            0
        } else {
            self.bid[(cy * self.w + cx) as usize]
        }
    }

    pub fn bid_at(&self, x: i32, y: i32) -> u8 {
        let (cx, cy) = self.cell(x, y);
        self.bid_cell(cx, cy)
    }

    pub fn in_bounds(&self, x: i32, y: i32) -> bool {
        let [sw, sh] = self.size_cm();
        x >= 0 && y >= 0 && x < sw && y < sh
    }

    pub fn walkable(&self, level: u8, x: i32, y: i32) -> bool {
        let Some(l) = self.levels.get(level as usize) else {
            return false;
        };
        self.in_bounds(x, y) && self.bid_at(x, y) == l.building
    }

    pub fn eye_on(&self, level: u8, p: [i32; 3]) -> Eye {
        let l = &self.levels[level as usize];
        if l.building == 0 {
            Eye {
                p,
                inside: 0,
                roof: 0,
            }
        } else if l.z_cm >= self.bheight[l.building as usize] {
            Eye {
                p,
                inside: 0,
                roof: l.building,
            }
        } else {
            Eye {
                p,
                inside: l.building,
                roof: 0,
            }
        }
    }

    /// Integer 2.5D raycast: Bresenham over cells, ray height interpolated per step. Endpoints excluded.
    pub fn los(&self, a: Eye, b: Eye) -> bool {
        // An eye below the parapet top on a roof is behind the parapet (except to someone on the same roof).
        for e in [a, b] {
            if e.roof != 0
                && a.roof != b.roof
                && e.p[2] < self.bheight[e.roof as usize] + self.parapet_cm
            {
                return false;
            }
        }
        let (mut cx, mut cy) = self.cell(a.p[0], a.p[1]);
        let (tx, ty) = self.cell(b.p[0], b.p[1]);
        let dx = (tx - cx).abs();
        let dy = -(ty - cy).abs();
        let (sx, sy) = ((tx - cx).signum(), (ty - cy).signum());
        let n = dx.max(-dy) as i64;
        let mut err = dx + dy;
        let mut i: i64 = 0;
        loop {
            if cx == tx && cy == ty {
                return true;
            }
            let e2 = 2 * err;
            if e2 >= dy {
                err += dy;
                cx += sx;
            }
            if e2 <= dx {
                err += dx;
                cy += sy;
            }
            i += 1;
            if cx == tx && cy == ty {
                return true;
            }
            let id = self.bid_cell(cx, cy);
            if id == 0 || id == a.inside || id == b.inside {
                continue;
            }
            let mut hgt = self.bheight[id as usize];
            if id == a.roof || id == b.roof {
                hgt += self.parapet_cm;
            }
            let z = a.p[2] as i64 + (b.p[2] - a.p[2]) as i64 * i / n;
            if hgt as i64 > z {
                return false;
            }
        }
    }

    fn nav_idx(&self, x: i32, y: i32) -> Option<usize> {
        let s = self.cell_cm * NAV;
        let (nx, ny) = (x.div_euclid(s), y.div_euclid(s));
        if nx < 0 || ny < 0 || nx >= self.nav_w || ny >= self.nav_h {
            None
        } else {
            Some((ny * self.nav_w + nx) as usize)
        }
    }

    fn nav_center(&self, i: usize) -> [i32; 2] {
        let s = self.cell_cm * NAV;
        let (nx, ny) = (i as i32 % self.nav_w, i as i32 / self.nav_w);
        [nx * s + s / 2, ny * s + s / 2]
    }

    fn nearest_nav(&self, x: i32, y: i32) -> Option<usize> {
        let s = self.cell_cm * NAV;
        for r in 0..8i32 {
            for dy in -r..=r {
                for dx in -r..=r {
                    if dx.abs() != r && dy.abs() != r {
                        continue;
                    }
                    if let Some(i) = self.nav_idx(x + dx * s, y + dy * s) {
                        if self.nav_ok[i] {
                            return Some(i);
                        }
                    }
                }
            }
        }
        None
    }

    /// Straight street-level walk is clear (sampled every half cell).
    pub fn clear_line(&self, a: [i32; 2], b: [i32; 2]) -> bool {
        let d = stringer_score::fx::len2((b[0] - a[0]) as i64, (b[1] - a[1]) as i64);
        let steps = (d / (self.cell_cm as i64 / 2)).max(1);
        (0..=steps).all(|k| {
            let x = a[0] as i64 + (b[0] - a[0]) as i64 * k / steps;
            let y = a[1] as i64 + (b[1] - a[1]) as i64 * k / steps;
            self.walkable(0, x as i32, y as i32)
        })
    }

    /// Street-level A* on the 1 m nav grid, then string-pulled to corner waypoints. Ends at `to` exactly.
    pub fn path(&self, from: [i32; 2], to: [i32; 2]) -> Vec<[i32; 2]> {
        if self.clear_line(from, to) {
            return vec![to];
        }
        let (Some(s), Some(g)) = (
            self.nearest_nav(from[0], from[1]),
            self.nearest_nav(to[0], to[1]),
        ) else {
            return Vec::new();
        };
        let n = self.nav_ok.len();
        let mut cost = vec![u32::MAX; n];
        let mut prev = vec![u32::MAX; n];
        let mut open = BinaryHeap::new();
        let hfn = |i: usize| {
            let (x, y) = (
                (i as i32 % self.nav_w - g as i32 % self.nav_w).abs(),
                (i as i32 / self.nav_w - g as i32 / self.nav_w).abs(),
            );
            (10 * x.max(y) + 4 * x.min(y)) as u32
        };
        cost[s] = 0;
        open.push(Reverse((hfn(s), s)));
        while let Some(Reverse((_, i))) = open.pop() {
            if i == g {
                break;
            }
            let (x, y) = (i as i32 % self.nav_w, i as i32 / self.nav_w);
            for (dx, dy, c) in [
                (1, 0, 10),
                (-1, 0, 10),
                (0, 1, 10),
                (0, -1, 10),
                (1, 1, 14),
                (1, -1, 14),
                (-1, 1, 14),
                (-1, -1, 14),
            ] {
                let (nx, ny) = (x + dx, y + dy);
                if nx < 0 || ny < 0 || nx >= self.nav_w || ny >= self.nav_h {
                    continue;
                }
                let j = (ny * self.nav_w + nx) as usize;
                if !self.nav_ok[j]
                    || (dx != 0
                        && dy != 0
                        && (!self.nav_ok[(y * self.nav_w + nx) as usize]
                            || !self.nav_ok[(ny * self.nav_w + x) as usize]))
                {
                    continue;
                }
                let nc = cost[i] + c;
                if nc < cost[j] {
                    cost[j] = nc;
                    prev[j] = i as u32;
                    open.push(Reverse((nc + hfn(j), j)));
                }
            }
        }
        if cost[g] == u32::MAX {
            return Vec::new();
        }
        let mut cells = vec![g];
        let mut c = g;
        while c != s {
            c = prev[c] as usize;
            cells.push(c);
        }
        cells.reverse();
        let pts: Vec<[i32; 2]> = cells
            .iter()
            .map(|&i| self.nav_center(i))
            .chain(std::iter::once(to))
            .collect();
        let mut out = Vec::new();
        let mut cur = from;
        let mut j = 0;
        while j < pts.len() {
            while j + 1 < pts.len() && self.clear_line(cur, pts[j + 1]) {
                j += 1;
            }
            cur = pts[j];
            out.push(cur);
            j += 1;
        }
        out
    }
}

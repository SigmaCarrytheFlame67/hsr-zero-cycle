//! Deterministic game simulation streams compatible with CPython's random.Random.
//! A search branch only needs its own cursor until the next 624-word refresh.
use std::sync::Arc;
pub mod audit;
pub mod dreamlit;
pub mod firewall;
pub mod mushy;
pub mod planars;
pub mod targeting;

const N: usize = 624;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PyRng {
    words: Arc<[u32; N]>,
    pos: usize,
}

impl PyRng {
    pub fn new(seed: u64) -> Self {
        let keys = [seed as u32, (seed >> 32) as u32];
        Self::from_words(&keys[..if keys[1] == 0 { 1 } else { 2 }])
    }

    /// Use the little-endian limbs of a nonnegative Python integer seed.
    pub fn from_words(keys: &[u32]) -> Self {
        let keys = if keys.is_empty() { &[0u32][..] } else { keys };
        let mut a = [0u32; N];
        a[0] = 19_650_218;
        for i in 1..N {
            let v = a[i - 1];
            a[i] = (v ^ (v >> 30))
                .wrapping_mul(1_812_433_253)
                .wrapping_add(i as u32);
        }
        let mut i = 1;
        for step in 0..N.max(keys.len()) {
            let j = step % keys.len();
            let v = a[i - 1];
            a[i] = (a[i] ^ (v ^ (v >> 30)).wrapping_mul(1_664_525))
                .wrapping_add(keys[j])
                .wrapping_add(j as u32);
            i += 1;
            if i == N {
                a[0] = a[N - 1];
                i = 1;
            }
        }
        for _ in 1..N {
            let v = a[i - 1];
            a[i] = (a[i] ^ (v ^ (v >> 30)).wrapping_mul(1_566_083_941)).wrapping_sub(i as u32);
            i += 1;
            if i == N {
                a[0] = a[N - 1];
                i = 1;
            }
        }
        a[0] = 1 << 31;
        Self {
            words: Arc::new(a),
            pos: N,
        }
    }

    #[cold]
    fn refresh(&mut self) {
        let a = Arc::make_mut(&mut self.words);
        for i in 0..N {
            let v = (a[i] & 0x8000_0000) | (a[(i + 1) % N] & 0x7fff_ffff);
            a[i] = a[(i + 397) % N] ^ (v >> 1) ^ ((v & 1).wrapping_neg() & 0x9908_b0df);
        }
        self.pos = 0;
    }

    #[inline]
    fn word(&mut self) -> u32 {
        if self.pos == N {
            self.refresh()
        }
        let mut y = self.words[self.pos];
        self.pos += 1;
        y ^= y >> 11;
        y ^= (y << 7) & 0x9d2c_5680;
        y ^= (y << 15) & 0xefc6_0000;
        y ^ (y >> 18)
    }

    #[inline]
    pub fn random(&mut self) -> f64 {
        let x = self.word() >> 5;
        let y = self.word() >> 6;
        (x as f64 * 67_108_864. + y as f64) / 9_007_199_254_740_992.
    }

    #[inline]
    pub fn uniform(&mut self, lo: f64, hi: f64) -> f64 {
        lo + (hi - lo) * self.random()
    }

    pub fn getrandbits(&mut self, k: u32) -> u32 {
        assert!(k <= 32);
        if k == 0 {
            0
        } else {
            self.word() >> (32 - k)
        }
    }

    /// random.choice samples by rejection, even for a singleton.
    #[inline]
    pub fn randbelow(&mut self, n: usize) -> usize {
        assert!(n > 0 && n <= u32::MAX as usize);
        let k = n.ilog2() + 1;
        loop {
            let r = self.getrandbits(k) as usize;
            if r < n {
                return r;
            }
        }
    }
    pub fn randint(&mut self, a: i32, b: i32) -> i32 {
        assert!(a <= b);
        let width = b as i64 - a as i64 + 1;
        assert!(width <= u32::MAX as i64);
        (a as i64 + self.randbelow(width as usize) as i64) as i32
    }
    pub fn choice<T: Copy>(&mut self, items: &[T]) -> T {
        items[self.randbelow(items.len())]
    }
    pub fn shuffle<T>(&mut self, items: &mut [T]) {
        for i in (1..items.len()).rev() {
            items.swap(i, self.randbelow(i + 1));
        }
    }
    /// random.choices uses a float draw, including when every weight is equal.
    pub fn weighted_index(&mut self, weights: &[f64]) -> usize {
        let sum = weights.iter().fold(0., |acc, w| acc + w);
        assert!(sum.is_finite() && sum > 0.);
        let target = self.random() * sum;
        let mut acc = 0.;
        for (i, w) in weights.iter().enumerate() {
            acc += w;
            if target < acc {
                return i;
            }
        }
        weights.len() - 1
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn python_integer_seeding_and_random() {
        assert_eq!(PyRng::new(0).random(), 0.8444218515250481);
        assert_eq!(PyRng::new((1 << 48) + 12345).random(), 0.23681497328059697);
        assert_eq!(PyRng::new(u32::MAX as u64).random(), 0.6353574441341173);
        let mut r = PyRng::new(21);
        assert_eq!(r.random(), 0.16494947983319797);
        assert_eq!(r.random(), 0.6897669242175674);
        assert_eq!(
            [1, 2, 3, 4, 5, 6, 7, 12, 16, 20].map(|n| r.randbelow(n)),
            [0, 1, 0, 3, 4, 1, 4, 8, 7, 0]
        );
        assert_eq!(
            [0, 1, 16, 32].map(|k| r.getrandbits(k)),
            [0, 0, 24316, 4006251560]
        );
        assert_eq!(
            [(); 6].map(|_| r.weighted_index(&[8., 11., 1., 3.])),
            [1, 0, 1, 0, 0, 0]
        );
        let mut units = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9];
        r.shuffle(&mut units);
        assert_eq!(units, [5, 1, 9, 8, 3, 4, 2, 0, 7, 6]);
        assert_eq!(r.uniform(0.5, 7.3), 0.6579242456907686);
    }

    #[test]
    fn cloned_streams_cross_refresh_independently() {
        let mut r = PyRng::new(21);
        let snapshot = r.clone();
        let positions = [0, 226, 227, 623, 624, 625, 1247, 1248, 1273];
        let mut actual = Vec::new();
        for i in 0..=1273 {
            let n = r.word();
            if positions.contains(&i) {
                actual.push(n);
            }
        }
        assert_eq!(
            actual,
            [
                708452615, 2057174209, 212180447, 3400310942, 75615495, 2829152708, 119339566,
                2688283944, 2859758709
            ]
        );
        assert_eq!(snapshot, PyRng::new(21));
        let mut late = r.clone();
        for _ in 0..700 {
            assert_eq!(r.random(), late.random());
        }
    }
}

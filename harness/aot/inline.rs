// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0

// Each exported reduction uses the same ABI as the C++ scalar loop.
// Only the FFI conversion is unsafe. Table indexing remains bounds-checked.
macro_rules! define_lookup {
    ($name:ident, $elem:ty, $count:expr, $mask:expr, $h:expr, $fast:expr,
     $s1:expr, $s2:expr, $s3:expr, $s4:expr, $s5:expr, $range:expr) => {
        #[no_mangle]
        pub unsafe extern "C" fn $name(keys: *const u32, n: usize,
                                       data: *const $elem) -> u32 {
            #[inline]
            fn vertex(x: u32, second: bool) -> usize {
                let a: u32 = if second { $s2 } else { $s1 };
                let b: u32 = if second { $s5 } else { $s4 };
                let s: u32 = $s3;
                let shift = (s >> if second { 16 } else { 8 }) & 31;
                let simple = (s >> if second { 8 } else { 0 }) & 31;
                let p = x.wrapping_mul(a);
                let y = match $h {
                    0 if !$fast => return ((p >> simple) & $range) as usize,
                    0 => p.rotate_right(simple),
                    1 => p,
                    2 => p.rotate_right(shift),
                    3 => p.rotate_right(shift).wrapping_mul(b),
                    4 => (x ^ (x >> shift)).wrapping_mul(a),
                    5 => (p ^ (p >> shift)).wrapping_mul(b),
                    _ => unreachable!(),
                };
                if $fast {
                    let offset = if second { $range } else { 0 };
                    offset as usize + ((u64::from(y) * $range) >> 32) as usize
                } else {
                    (y >> (s & 31)) as usize
                }
            }

            #[inline]
            fn index(k: u32, table: &[$elem]) -> u32 {
                let a = table[vertex(k, false)] as u32;
                let b = table[vertex(k, true)] as u32;
                a.wrapping_add(b) & $mask
            }

            // Driver loads the exact typed buffers declared in the manifest.
            let table = std::slice::from_raw_parts(data, $count);
            let queries = std::slice::from_raw_parts(keys, n);
            let mut acc = 0;
            for &key in queries {
                acc ^= index(key, table);
            }
            acc
        }
    }
}

include!("cases.rs");

//! Blue smoke from lightField in KIexster/lightkeeper (app.js), drawn directly into the launcher bitmap.
use crate::canvas::{blend, Canvas};

const STEP: f32 = 5.0;
const ORDER: [u8; 16] = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
type Point = (f32, f32);

#[derive(Default)]
pub struct Backdrop {
    gradients: Vec<Point>,
    grid: Vec<f32>,
    trail: Vec<(Point, f32)>,
    rings: Vec<(Point, f32)>,
    pointer: Option<Point>,
}

fn mix(a: f32, b: f32, t: f32) -> f32 {
    a + (b - a) * t
}

fn noise(g: &[Point], x: f32, y: f32) -> f32 {
    let (i, j) = (x.floor(), y.floor());
    let p = i as i32 + 256 * j as i32;
    let (x, y) = (x - i, y - j);
    let dot = |k: i32, u: f32, v: f32| {
        let (a, b) = g[(p + k) as u16 as usize];
        a * u + b * v
    };
    let smooth = |t: f32| t * t * (3.0 - 2.0 * t);
    mix(
        mix(dot(0, x, y), dot(1, x - 1.0, y), smooth(x)),
        mix(dot(256, x, y - 1.0), dot(257, x - 1.0, y - 1.0), smooth(x)),
        smooth(y),
    )
}

fn ridges(g: &[Point], mut x: f32, mut y: f32) -> f32 {
    let (mut sum, mut gain) = (0.0, 1.62);
    for _ in 0..4 {
        sum += gain * noise(g, x, y).abs();
        gain *= 0.32;
        x *= 2.6;
        y *= 2.6;
    }
    sum
}

impl Backdrop {
    fn interact(&mut self, step: f32, mouse: Option<Point>, click: bool) {
        for (_, age) in &mut self.rings {
            *age += step / 1.2;
        }
        self.rings.retain(|r| r.1 < 1.0);
        for (_, age) in &mut self.trail {
            *age += step / 0.7;
        }
        if let Some(p) = mouse {
            if self.pointer.is_none_or(|q| (p.0 - q.0).hypot(p.1 - q.1) >= 0.025) {
                self.pointer = Some(p);
                if self.trail.len() == 12 {
                    self.trail.remove(0);
                }
                self.trail.push((p, 0.0));
            } else if let Some(last) = self.trail.last_mut() {
                last.1 = 0.0;
            }
            if click {
                if self.rings.len() == 3 {
                    self.rings.remove(0);
                }
                self.rings.push((p, 0.0));
            }
        } else {
            self.pointer = None;
        }
        self.trail.retain(|p| p.1 < 1.0);
    }

    pub fn draw(&mut self, canvas: &mut Canvas, time: f32, step: f32, mouse: Option<Point>, click: bool) {
        if self.gradients.is_empty() {
            // Use the same seed and float rounding as the website's Float32Arrays.
            let mut seed = 873u32;
            self.gradients = (0..65536)
                .map(|_| {
                    seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
                    let angle = (seed as f32 / 4294967296.0) as f64 * std::f64::consts::TAU;
                    (angle.cos() as f32, angle.sin() as f32)
                })
                .collect();
        }
        let (width, height) = (canvas.w as usize, canvas.h as usize);
        if width == 0 || height == 0 {
            return;
        }
        let s = canvas.scale;
        let (w, h) = (width as f32 / s, height as f32 / s);
        self.interact(step, mouse.map(|(x, y)| ((x - w * 0.5) / h, 0.5 - y / h)), click);
        // Sample every third smoke pixel. Repeat each dithered pixel at display scale.
        let pixel = if w < 700.0 { 2.0 } else { 3.0f32 }.max((w * h / 250000.0).sqrt()) * s;
        let nx = (width as f32 / pixel).ceil() as usize;
        let ny = (height as f32 / pixel).ceil() as usize;
        let cols = nx.div_ceil(3) + 1;
        let rows = ny.div_ceil(3) + 1;
        self.grid.resize(cols * rows, 0.0);
        let t = time * 0.032;
        for j in 0..rows {
            let y = 0.5 - (j * 3) as f32 / ny as f32;
            for i in 0..cols {
                let x = ((i * 3) as f32 - nx as f32 * 0.5) / ny as f32;
                let mut glow = 0.0f32;
                for &((cx, cy), age) in &self.trail {
                    let d = (x - cx).powi(2) + (y - cy).powi(2);
                    glow = glow.max((1.0 - age) * (1.0 - d / 0.1225).max(0.0).powi(2));
                }
                let mut ripple = 0.0f32;
                for &((cx, cy), age) in &self.rings {
                    let band = ((x - cx).hypot(y - cy) - age) / 0.042;
                    ripple = ripple.max(0.72 * (-band * band).exp() * (1.0 - age).powi(2));
                }
                let (u, v) = (x / 1.6 + 0.41, y / 1.6 + 0.72);
                let bend = ridges(&self.gradients, u - t, v - t) + 0.035 * ripple + 0.065 * glow;
                self.grid[j * cols + i] = 1.05 * ridges(&self.gradients, u + bend, v + bend) - 0.14 + 0.32 * glow + 0.31 * ripple;
            }
        }
        let pixels = canvas.pixels();
        for y in 0..ny {
            let row = y / 3 * cols;
            let v = (y % 3) as f32 / 3.0;
            let start = (y * height / ny) * width;
            let line = &mut pixels[start..start + width];
            for x in 0..nx {
                let i = row + x / 3;
                let u = (x % 3) as f32 / 3.0;
                let a = mix(mix(self.grid[i], self.grid[i + 1], u), mix(self.grid[i + cols], self.grid[i + cols + 1], u), v);
                let threshold = (ORDER[(y % 4) * 4 + x % 4] as f32 + 0.5) / 16.0;
                let light = ((a - threshold) * 6.0 + 0.39).clamp(0.0, 1.0);
                let high = (a - 0.36).clamp(0.0, 1.0);
                let r = ((23.0 + 42.0 * high) * light + 0.5) as u32;
                let g = (2.5 + (100.0 + 86.0 * high) * light) as u32;
                let b = (6.5 + 249.0 * light) as u32;
                line[x * width / nx..(x + 1) * width / nx].fill(0xff000000 | r << 16 | g << 8 | b);
            }
            for dst in (start + width..((y + 1) * height / ny) * width).step_by(width) {
                pixels.copy_within(start..start + width, dst);
            }
        }
    }
}

/// How long the opening covers the window, in seconds
pub const OPENING: f32 = 1.5;

/// The window opens as a blue disc with the mark, which closes on the middle
pub fn opening(canvas: &mut Canvas, age: f32, logo: impl FnOnce(&mut Canvas, f32)) {
    let part = ((OPENING - age) / 0.45).clamp(0.0, 1.0);
    if part <= 0.0 {
        return;
    }
    let s = canvas.scale;
    let (w, h) = (canvas.w as f32, canvas.h as f32);
    let radius = w.hypot(h) * 0.51 * part * part * (3.0 - 2.0 * part);
    let across = canvas.w as usize;
    let dots = (STEP * s).max(2.0);
    for (y, line) in canvas.pixels().chunks_exact_mut(across).enumerate() {
        let dy = y as f32 - h / 2.0;
        let half = (radius * radius - dy * dy).max(0.0).sqrt();
        let row = y as f32 % dots < dots * 0.45;
        for (x, p) in line.iter_mut().enumerate() {
            let inside = half - (x as f32 - w / 2.0).abs();
            if inside > 0.0 {
                let c = if row && x as f32 % dots < dots * 0.45 { 0xFF25_3E70 } else { 0xFF1A_2D55 };
                *p = blend(*p, c, inside);
            }
        }
    }
    let size = (radius / s * 0.46).min(h / s * 0.17 * (age * 1.2).min(1.0));
    logo(canvas, size);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn smoke_moves_and_interaction_fades() {
        let mut bg = Backdrop::default();
        let mut c = Canvas::new(560, 340, 0.5);
        bg.draw(&mut c, 1.0, 0.0, None, false);
        let initial = c.pixels().to_vec();
        bg.draw(&mut c, 4.0, 0.0, None, false);
        let idle = c.pixels().to_vec();
        assert_ne!(idle, initial);
        let mouse = Some((560.0, 340.0));
        bg.draw(&mut c, 4.0, 0.0, mouse, false);
        let hover = c.pixels().to_vec();
        assert_ne!(hover, idle);
        bg.draw(&mut c, 4.0, 0.0, mouse, true);
        bg.draw(&mut c, 4.0, 0.36, mouse, false);
        assert_ne!(c.pixels(), hover);
        bg.draw(&mut c, 4.0, 1.3, None, false);
        assert_eq!(c.pixels(), idle);
    }

    #[test]
    fn fractional_scale_covers_every_pixel() {
        let mut bg = Backdrop::default();
        let mut c = Canvas::new(1400, 850, 1.25);
        c.pixels().fill(0);
        bg.draw(&mut c, 2.5, 0.02, None, false);
        assert!(c.pixels().iter().all(|p| p >> 24 == 255));
    }
}

// The player's own body (loader/src/own_body.c), moved by the game's bones of the character.
#version 450
layout(location=0) in vec3 at;
layout(location=1) in vec3 normal;
layout(location=2) in vec2 uv;
layout(location=3) in uvec4 bone;
layout(location=4) in vec4 weight;
layout(location=5) in uint picture;
layout(location=0) out vec2 o_uv;
layout(location=1) out vec3 o_normal;
layout(location=2) out vec3 o_eye;      // from here to the eye
layout(location=3) flat out uint o_picture;
layout(location=4) flat out int o_first;
layout(set=0, binding=0, std430) readonly buffer Actors { vec4 rows[]; };  // of each: 4 of the camera, 3 of the world, the eye, 3 of each bone, 18 of the material
layout(location=5) out vec4 o_whole;    // of the crystal: where in a face, and which face
layout(location=6) out vec4 o_piece;    // where in a piece of it, and the time
layout(location=7) flat out vec4 o_lamp;  // from the crystal to the eye, and how bright it is

// ---- the character screen: his feathers and the crystal in his hand ----
// From the CN Character Lab by criersjs7030-ux (AGPL-3.0, NOTICE.md): profiles/h113/presentation, feather.glsl and crystal.vert.glsl. The rows from
// 252 on are those of own_body.c (lamp): where the crystal is and how much of it is there, and whether it comes apart.
vec3 to_world(int a, vec3 p) { vec4 v = vec4(p, 1); return vec3(dot(rows[a + 4], v), dot(rows[a + 5], v), dot(rows[a + 6], v)); }
vec4 to_screen(int a, vec3 p) { vec4 w = vec4(p, 1); return vec4(dot(rows[a], w), -dot(rows[a + 1], w), dot(rows[a + 2], w), dot(rows[a + 3], w)); }
float chance(float x) {
    vec3 p = fract(x * vec3(.1031, .11369, .13787));
    p += dot(p, p.yzx + 19.19);
    return fract((p.x + p.y) * p.z);
}
vec3 lattice(int r, int col, int f) {  // a corner of the pieces of a face; those on its edges stay, so that no light comes through
    vec3 p = vec3(6 - r, r - col, col);
    if (min(p.x, min(p.y, p.z)) > 0.) {
        float k = float(f * 49 + r * 7 + col);
        vec2 shift = .43 * (vec2(chance(k), chance(k + 242.)) - .5);
        p += vec3(shift, -shift.x - shift.y);
    }
    return p / 6.;
}
vec3 tumble(vec3 p, vec3 axis, float angle) { return p * cos(angle) + cross(axis, p) * sin(angle) + axis * dot(axis, p) * (1. - cos(angle)); }
void crystal(int a, vec4 lamp, float t) {
    int id = int(uv.x);
    bool apart = rows[a + 253].x > .5;
    o_uv = vec2(-1, 0); o_whole = vec4(0); o_piece = vec4(0); o_normal = vec3(0, 0, 1); o_eye = vec3(0);
    gl_Position = vec4(0, 0, -1, 1);  // not there
    if (lamp.w <= .001 || (!apart && id >= 72)) return;
    float phase = t - 5.65, face;
    const vec3 tip[4] = vec3[4](vec3(0, .112, 0), vec3(-.092, -.052, .0531), vec3(.092, -.052, .0531), vec3(0, -.052, -.1062));
    const ivec3 side[4] = ivec3[4](ivec3(0, 1, 2), ivec3(0, 2, 3), ivec3(0, 3, 1), ivec3(3, 2, 1));
    int corner = id % 3;
    vec3 local, n, bary = vec3(corner == 0, corner == 1, corner == 2), whole = bary;
    if (id >= 60) {
        int piece = (id - 60) / 3, k = piece % 144, f = apart ? k / 36 : k % 4;
        ivec3 j = side[f];
        float tilt = .056 * sin(phase * 2.1), r = .30 + phase * .31;
        mat3 spin = mat3(cos(r), 0, -sin(r), 0, 1, 0, sin(r), 0, cos(r)) * mat3(1, 0, 0, 0, cos(tilt), sin(tilt), 0, -sin(tilt), cos(tilt));
        local = spin * tip[j[corner]] * lamp.w;
        n = spin * normalize(cross(tip[j.y] - tip[j.x], tip[j.z] - tip[j.x]));
        face = float(f);
        if (apart) {
            int cell = k % 36, row = int(floor(sqrt(float(cell)) + .0001)), j0 = cell - row * row, i = j0 / 2;
            vec3 A = lattice(row, i, f), B = lattice(row + 1, i + (j0 % 2), f), C = lattice(row + 1 - (j0 % 2), i + 1, f), centre = (A + B + C) / 3.;
            whole = mat3(A, B, C) * bary;
            mat3 surface = spin * mat3(tip[j.x], tip[j.y], tip[j.z]);
            vec3 mid = surface * centre;
            float key = float(k + 3), h = chance(key), g = chance(key + 163.), d = chance(key + 357.);
            float edge = max(centre.x, max(centre.y, centre.z));  // the corners go first
            float age = (t - 6.91 - .64 * (.95 - edge) - .145 * h) / (.53 + .26 * g), u = max(0., age);
            vec3 away = normalize(mid + .031 * vec3(g - .5, h - .5, d - .5));
            vec3 drift = vec3(away.x, .3 * away.y, away.z) * (.044 + .096 * d) * u * (.67 + .33 * u) + vec3(.014 * u * u, (.057 + .136 * g) * u * u, 0);
            vec3 axis = normalize(vec3(g - .47, h - .61, d - .38));
            float angle = (d > .5 ? 1. : -1.) * (1.9 + h * 4.) * u;
            local = mid + drift + tumble(surface * (whole - centre), axis, angle);
            n = tumble(n, axis, angle);
            o_uv = vec2(age, h);
            if (piece >= 144) {  // its dust
                float life = (age - .16) / 1.04, w = (.0014 + .0022 * g) * sin(3.1415926 * clamp(life, 0., 1.));
                local = mid + drift * .85 + axis * (.042 * u) + vec3((bary.y - bary.z) * w, (bary.x - .45) * w * 3.5, 0);
                face = 7. + d;
                o_uv.x = life;
            }
        }
    } else {  // sparks that rise around it
        float s = float(id / 3), life = fract(s * .618034 + t * (.45 + .286 * fract(s * .724)));
        float r = s * 2.39996 + life * .72 + phase * .14, spread = .051 + .079 * fract(1.27 * s + .34) + .028 * life;
        float flicker = sin(3.1415926 * life) * (.65 + .35 * sin(11. * t + 1.13 * s));
        float w = (.0014 + .0029 * fract(s * .339 + .179)) * flicker * (1. - smoothstep(7.1, 7.86, t));
        local = (vec3(spread * cos(r), -.094 + life * (.17 + .105 * fract(s * .377)), spread * sin(r)) + vec3((bary.y - bary.z) * w, (bary.x - .45) * w * 3.2, 0)) * lamp.w;
        n = vec3(0, 0, 1);
        face = 5. + flicker;
    }
    vec3 world = to_world(a, lamp.xyz + local);
    gl_Position = to_screen(a, world);
    o_normal = normalize(to_world(a, n) - to_world(a, vec3(0)));
    o_eye = rows[a + 7].xyz - world;
    o_whole = vec4(whole, face);
    o_piece = vec4(bary, t);
}
void feathers(inout vec3 p, inout vec3 n, float t) {  // those of the collar: their roots stay, their tips wave
    vec3 d = p - vec3(0, 1.55, .005);
    float radius = length(d * vec3(1, .65, 1)), span = radius - .204;
    if (span <= 0.) return;
    vec3 u = normalize(d), tangent = normalize(vec3(-u.z, 0, u.x)), lift = cross(tangent, u);
    float m = min(span * 8., 1.), gate = m * m * (3. - 2. * m), soft = 1. / (1. + 1.65 * span), reach = span * soft * gate;
    vec3 lag = vec3(4, 4.65, 6.1);  // whole waves in the twelve seconds
    vec3 phase = vec3(3, 5, 8) * t * .523598775598299 - lag * span + vec3(dot(u, vec3(1.82, -.43, -1.2)), dot(u, vec3(-2.4, 1.75, 2.2)), dot(u, vec3(4.2, 3.1, -3.8)));
    vec3 s = sin(phase), c = cos(phase), heave = vec3(.113, .043, .018);
    vec2 drift = vec2(.029, .020);
    float f = min(span * 12., 1.), extra = .04 + .115 * smoothstep(-.75, -.38, u.z);
    extra *= smoothstep(.18, .60, abs(u.x)) * (1. - .5 * smoothstep(.30, .57, u.z));
    float gain = 1. + extra * f * f * (3. - 2. * f);
    vec3 wave = lift * dot(heave, s) + tangent * dot(drift, c.xy), bend = .024 * lift + gain * wave;
    p += reach * bend;
    float slope = soft * (gate * soft + span * 48. * m * (1. - m));
    vec3 db = tangent * dot(drift, s.xy * lag.xy) - lift * dot(heave, c * lag);
    vec3 delta = bend * slope + reach * (gain * db + extra * 72. * f * (1. - f) * wave), grad = d * vec3(1, .4225, 1) / radius;
    n -= grad * (dot(n, delta) / (1. + dot(grad, delta)));
}

// ---- the swarm that closes around him when his Super begins (docs/antonio.md), all of it Ours ----
// Each nanite is four triangles: uv.x is which one. The rows from 240 on are those of own_body.c (swarm): the time, when it is closed, when it bursts
// and when it is gone; how wide, how high, how big and how bright; two colours, the second with how many have it. It comes in rings from the
// ground, weaves strands that cross each other, draws together and bursts. With 262144 it is no nanite but what one leaves in the air, a soft
// picture that looks at the eye (at.xy is its corner): a glow around the hot ones, smoke of the second colour around the plates.
vec3 of_bone(int a, int b, vec3 p) { vec4 v = vec4(p, 1); int r = a + 8 + b * 3; return vec3(dot(rows[r], v), dot(rows[r + 1], v), dot(rows[r + 2], v)); }
void nanite(int a) {
    vec4 when = rows[a + 240], shape = rows[a + 241];
    float t = when.x, id = uv.x, h = chance(id + 1.), g = chance(id + 9001.), d = chance(id + 17003.), e = chance(id + 26007.);
    float s = 2. * h - 1., strand = mod(id, 12.), way = mod(strand, 2.) < .5 ? 1. : -1.;
    bool woven = d < .58, lining = d > .66;  // the lining: plates close to him, so that one does not see through; the rest flies around it
    float turn = woven ? strand * .5235988 + way * (2.4 * s + 1.5 * t) + .15 * (g - .5) : 6.2831853 * g + (e < .5 ? 1. : -1.) * (lining ? 1. : 3. + 4. * e) * t;
    float come = clamp((t - when.y * (.5 * h + .15 * g)) / (when.y * .35), 0., 1.), on = come * come * (3. - 2. * come);
    // Around the middle of him: between his back and his knees, which he draws up
    vec3 p, middle = .5 * of_bone(a, 42, vec3(0, 1.05, 0)) + .25 * (of_bone(a, 39, vec3(-.14, .55, -.03)) + of_bone(a, 11, vec3(.14, .55, -.03)));
    float tight = 1. - .08 * smoothstep(when.z - .22, when.z, t) + .03 * sin(9. * t + 5. * s), out_ = woven ? 1. : lining ? .9 : 1.06 + .22 * e;
    float round_ = sqrt(max(0., 1. - s * s)) * shape.x * tight * out_;
    float angle = turn - 2.6 * (1. - on), far = mix(1.4 + 1.5 * e, round_, on);
    p = vec3(middle.x * on + far * cos(angle), mix(.04, middle.y + s * shape.y * tight * out_, on * on), middle.z * on + far * sin(angle));
    float u = clamp((t - when.z - .08 * g) / (when.w - when.z - .08), 0., 1.), gone = 1. - exp(-3.2 * u);
    vec3 away = normalize(p - middle + vec3(0, .15, 0));
    p += away * gone * (.5 + 1.5 * e) + vec3(-away.z, 0, away.x) * gone * .8 * way + vec3(0, (.5 * d - 1.1 * u) * u, 0);
    p.y = max(p.y, .01);
    float size = shape.z * (.55 + .9 * e) * (lining ? 2.4 * (1. - smoothstep(.02, .22, u)) : 1.) * smoothstep(0., .15, come + .05 * t) * (1. - smoothstep(.1 + .3 * g, .6 + .4 * g, u));
    size *= smoothstep(.25, 1., length(rows[a + 7].xyz - to_world(a, p)));  // the camera is close behind him: what flies past it would fill the picture
    float wave = pow(.5 + .5 * sin(7. * s - 11. * t + strand), 6.), flash = smoothstep(when.z - .15, when.z, t) * (1. - u);
    float heat = clamp(lining ? .35 * flash : (e > .86 ? .8 : .03) + .75 * wave + .6 * flash, 0., 1.5), second = chance(id + 33013.) < rows[a + 243].w ? 1. : 0.;
    if ((picture & 262144u) != 0u) {
        float seen = clamp((come + .05 * t) * 3., 0., 1.) * smoothstep(.35, 1.3, length(rows[a + 7].xyz - to_world(a, p)));
        vec3 mid = to_world(a, p), f = normalize(rows[a + 7].xyz - mid), r = normalize(cross(vec3(0, 1, 0), f)), top = cross(f, r);
        float turned = 6.2831853 * g + (e - .5) * 3. * t, wide = lining ? (.20 + .22 * e) * (1. + 1.6 * gone) : .055 + .06 * e;
        vec2 c = mat2(cos(turned), sin(turned), -sin(turned), cos(turned)) * at.xy * wide;
        vec3 w = mid + r * c.x + top * c.y;
        gl_Position = to_screen(a, w);
        o_normal = f;
        o_eye = rows[a + 7].xyz - w;
        o_uv = at.xy;
        o_whole = vec4(lining ? .55 + .45 * flash : heat, lining ? 1. : second, 31. * h, lining ? 1. : 0.);
        o_piece = vec4(seen * (1. - smoothstep(.15 + .25 * g, .7 + .3 * g, u)) * shape.w, t, 0, 0);
        return;
    }
    vec3 axis = normalize(vec3(g - .5, d - .43, e - .5) + .001);
    float spin = (4. + 9. * e) * t + 40. * h;
    vec3 w = to_world(a, p + tumble(at * (lining ? vec3(1) : vec3(.5, .5, 1.3)), axis, spin) * size);
    gl_Position = to_screen(a, w);
    o_normal = normalize(to_world(a, tumble(normal, axis, spin)) - to_world(a, vec3(0)));
    o_eye = rows[a + 7].xyz - w;
    o_uv = vec2(heat * shape.w, second);
    o_whole = vec4(uv.y < .5, abs(uv.y - 1.) < .5, uv.y > 1.5, lining ? -e : e);  // where in the triangle; below 0: a plate
}

// What is on him while he is in his Super (draw_on_him of own_body.c; row 245: the time, and how much of it is there). at: a point of his skin, normal: the
// way from there, with the two bones of that point; where the skin looks is in what is left of the bones and the weights. uv.y: which corner
vec3 skinned(int a, vec3 p, float w) { vec4 v = vec4(p, w); int r = a + 8 + int(bone.x) * 3, q = a + 8 + int(bone.y) * 3; return weight.x * vec3(dot(rows[r], v), dot(rows[r + 1], v), dot(rows[r + 2], v)) + weight.y * vec3(dot(rows[q], v), dot(rows[q + 1], v), dot(rows[q + 2], v)); }
void on_him(int a) {
    const vec3 tip[4] = vec3[4](vec3(0, 0, 1.25), vec3(.5, 0, -.6), vec3(-.3, .42, -.6), vec3(-.3, -.42, -.6));
    const int side[12] = int[12](0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2);
    float t = rows[a + 245].x, much = rows[a + 245].y, id = uv.x, along = weight.w, h = chance(id + 1.), g = chance(id + 9001.), d = chance(id + 17003.), e = chance(id + 26007.);
    bool near_ = rows[a + 244].y > .5, air = (picture & 262144u) != 0u, wisp = air && uv.y > 5.5;
    vec3 up = normalize(vec3(bone.z, bone.w, weight.z * 255.) / 127.5 - 1.);
    float f = fract(h + t * (wisp ? .45 + .35 * g : .55 + .9 * g)), there = sin(3.14159265 * f);
    // Out of the hand and up the arm, and then in waves from the shoulder to the fingers
    float come = smoothstep(0., .25, 1.6 * t - (1. - along)), wave = pow(.5 + .5 * sin(16. * along - 7. * t + 1.2 * h), 9.), loose = d > .93 ? 1. : 0.;
    vec3 p = at + normal * f + up * (wisp ? .01 : .003 + .006 * there + .006 * wave + loose * there * (.02 + .05 * e) + (1. - much) * (.05 + .2 * e));
    vec3 w = to_world(a, skinned(a, p, 1.)), eye = rows[a + 7].xyz - w;
    bool unseen = near_ && (wisp || bone.x == 22u);  // right in front of the eye
    if (air) {
        int c = int(uv.y) % 6;
        vec2 corner = vec2(c == 0 || c == 3 || c == 5 ? -1. : 1., c < 2 || c == 3 ? -1. : 1.);
        if (wisp) w = to_world(a, skinned(a, at, 1.)) + normal * f;  // up, however he lies
        eye = rows[a + 7].xyz - w;
        vec3 look_ = normalize(eye), r = normalize(cross(vec3(0, 1, 0), look_)), top = cross(look_, r);
        float turned = 6.2831853 * g + (e - .5) * 3. * t;
        vec2 o = mat2(cos(turned), sin(turned), -sin(turned), cos(turned)) * corner * (unseen ? 0. : wisp ? (.05 + .09 * e) * (.6 + .8 * f) : .025 + .03 * e);
        w += r * o.x + top * o.y;
        gl_Position = to_screen(a, w);
        o_normal = look_; o_eye = rows[a + 7].xyz - w; o_uv = corner;
        o_whole = vec4(wisp ? 1. : .04 + .3 * wave, wisp ? 1. : 0., 31. * h, wisp ? 1. : 0.);
        o_piece = vec4(there * much * (wisp ? rows[a + 244].x * .5 * smoothstep(.3, 1.2, length(eye)) : come * rows[a + 241].w), t, 0, 0);
        return;
    }
    int corner = int(uv.y), k = corner % 3, n = corner / 3 * 3;
    vec3 z = normalize(normal + up * (.25 * sin(9. * t + 40. * h) + loose * .5) + 1e-5), x = normalize(cross(up, z) + 1e-5), y = cross(z, x);
    float size = unseen ? 0. : rows[a + 241].z * (.28 + .4 * e) * sqrt(there) * (.75 + .6 * wave) * come * much;
    vec3 q = tip[side[corner]] * vec3(.55, .4, 1.15) * size, n_ = cross(tip[side[n + 1]] - tip[side[n]], tip[side[n + 2]] - tip[side[n]]);
    w = to_world(a, skinned(a, p + x * q.x + y * q.y + z * q.z, 1.));
    gl_Position = to_screen(a, w);
    o_normal = normalize(to_world(a, skinned(a, x * n_.x + y * n_.y + z * n_.z, 0.)) - to_world(a, vec3(0)));
    o_eye = rows[a + 7].xyz - w;
    o_uv = vec2(clamp((e > .93 ? .7 : .02) + .85 * wave, 0., 1.4) * rows[a + 241].w, chance(id + 33013.) < .6 * rows[a + 243].w ? 1. : 0.);
    o_whole = vec4(k == 0, k == 1, k == 2, e);
}

// ---- the threads from his hands to somebody else (own_threads.c), all of it Ours ----
// bone.x: to whom, bone.y: 0 the left hand. Row 240: the time; 241 to 243 as for the swarm; 246 to 248: where each ends; 249: the seconds since it began;
// 250: how much of it is gone. s goes from the hand, 0, to the other end, 1. All that moves on them goes to the hand: he draws it out of whoever is there.
vec3 g_from, g_over, g_to, g_side, g_up;
float g_long;
vec3 middle_of(float s) { return mix(mix(g_from, g_over, s), mix(g_over, g_to, s), s); }
vec3 strand(float s, float k, float t) {  // k: which one; they begin in one point, wind around each other and meet again at the end
    float open = pow(max(0., sin(3.14159265 * clamp(s, 0., 1.))), .7), r = open * (.035 + .011 * min(g_long, 12.)) * (.55 + .45 * chance(k + 5.));
    float angle = k * 2.3999632 + 6.5 * s * (mod(k, 2.) < .5 ? 1. : -1.) + 1.9 * t + .8 * sin(5. * s - 2.3 * t + k);
    return middle_of(s) + (g_side * cos(angle) + g_up * sin(angle)) * r + g_up * open * .03 * sin(9. * s + 3.1 * t + 1.7 * k);
}
// ---- who is marked: a burst when his thread comes loose, and nanites that stay around him (all Ours) ----
// The rows are as for the threads: row 246 on has where his chest is, 249 the seconds since the burst, 250 how much of the mark is gone.
// Three rings are tilted around him. Most nanites fly on them, in swarms with a tail, and the rest where they like.
vec3 ring(int k, float angle, float wide) {
    float tilt = k == 0 ? .30 : k == 1 ? -.55 : .95, around = float(k) * 2.1;
    vec3 u = vec3(cos(around), 0, sin(around)), v = vec3(-sin(around) * cos(tilt), sin(tilt), cos(around) * cos(tilt));
    return (u * cos(angle) + v * sin(angle)) * wide;
}
vec3 flies(float h, float g, float d, float e, float t, float age) {  // where a nanite is from his chest
    int k = int(d * 2.999);
    float way = k == 1 ? -1. : 1.;
    vec3 blown = normalize(vec3(h, g, e) - .5 + 1e-4) * (.5 + 1.1 * g) * (1. - exp(-7. * age)), his;
    if (h < .72) {
        float tail = e * e * 1.5, swarm_ = floor(g * 2.) * 3.14159265;
        his = ring(k, way * (3.4 * t + swarm_ - tail), .72 + .05 * sin(5. * t + 9. * g) + .10 * (fract(g * 37.) - .5) * (.4 + tail)) + vec3(0, .08 * (fract(g * 91.) - .5) - .1, 0);
    } else {
        float turn = 6.2831853 * g + (e < .5 ? 1. : -1.) * (1.2 + 2. * e) * t;
        his = vec3(cos(turn), 0, sin(turn)) * (.45 + .2 * sin(2.3 * t + 17. * g)) + vec3(0, .85 * sin(1.1 * t * (.6 + e) + 31. * d) - .1, 0);
    }
    return mix(blown, his, smoothstep(.22, .95, age + .25 * (e - .5)));
}
void marks(int a) {
    const vec3 tip[4] = vec3[4](vec3(0, 0, 1.25), vec3(.5, 0, -.6), vec3(-.3, .42, -.6), vec3(-.3, -.42, -.6));
    const int side[12] = int[12](0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2);
    int who = int(bone.x);
    vec4 end = rows[a + 246 + who];
    gl_Position = vec4(0, 0, -1, 1);  // not there
    o_uv = vec2(0); o_normal = vec3(0, 0, 1); o_eye = vec3(0);
    if (end.w < .5) return;
    float t = rows[a + 240].x, age = rows[a + 249][who], gone = rows[a + 250][who], id = uv.x, key = id + 1409. * float(who) + 51001.;
    float h = chance(key + 1.), g = chance(key + 9001.), d = chance(key + 17003.), e = chance(key + 26007.), bright = rows[a + 241].w;
    vec3 eye = rows[a + 7].xyz, chest = end.xyz;
    t += 2. * float(who);
    float stays = 1. - smoothstep(0., 1., gone), fire = exp(-6. * age);
    int torn = int(rows[a + 251][who] + .5);  // by which blow of his claw, if by one
    if ((picture & 262144u) == 0u) {
        vec3 p = flies(h, g, d, e, t, age) * (1. + .9 * gone * gone) + vec3(0, .7 * gone * gone, 0);
        vec3 next = flies(h, g, d, e, t + .02, age + .02) * (1. + .9 * gone * gone) + vec3(0, .7 * gone * gone, 0);
        vec3 z = normalize(next - p + 1e-5), x = normalize(cross(vec3(0, 1, 0), z) + 1e-5), y;
        float spin = (3. + 6. * e) * t + 40. * h;
        p += chest;
        y = cross(z, x); x = x * cos(spin) + y * sin(spin); y = cross(z, x);
        float size = rows[a + 241].z * (.9 + 1.1 * g * g) * smoothstep(0., .05, age) * stays * smoothstep(.3, .9, length(eye - p));
        size = max(size, .0028 * length(eye - p) * smoothstep(0., .05, age) * stays);  // or nobody would see them from afar
        float wave = pow(.5 + .5 * sin(4. * t + 6.2831853 * d), 4.);
        int corner = int(uv.y), k = corner % 3, n = corner / 3 * 3;
        vec3 q = tip[side[corner]] * vec3(.5, .4, 1.5) * size, n_ = cross(tip[side[n + 1]] - tip[side[n]], tip[side[n + 2]] - tip[side[n]]);
        vec3 w = p + x * q.x + y * q.y + z * q.z;
        gl_Position = to_screen(a, w);
        o_normal = normalize(x * n_.x + y * n_.y + z * n_.z);
        o_eye = eye - w;
        o_uv = vec2(clamp((fract(g * 53.) > .45 ? 1. : .15) + .5 * wave + 1.1 * fire, 0., 1.4) * bright, chance(key + 33013.) < rows[a + 243].w ? 1. : 0.);
        o_whole = vec4(k == 0, k == 1, k == 2, e);
        return;
    }
    if (torn > 0 && at.z > .5 && (id < 1.5 || id > 7.5)) {  // the claw has torn him: four scratches over his chest as the blow went, each a light and its core, in the place of the wave and the sparks
        const float lean[6] = float[6](0., .30, -.62, .70, -.12, -1.15);  // how the blow went, seen from behind him: 0 level, more is down to the left
        int n = id < 1.5 ? int(id) : int(id) - 6;  // 0 to 9
        if (n > 7) return;
        bool core_ = n < 4;
        float j = float(n & 3) - 1.5, s = at.x, c = cos(lean[torn]), q = sin(lean[torn]), side_ = torn == 2 || torn == 5 ? 1. : -1.;
        vec3 f = normalize(eye - chest), r = normalize(cross(vec3(0, 1, 0), f)), up = cross(f, r);
        vec3 go = (r * c + up * q) * (torn == 1 || torn == 3 ? 1. : 1.), down = up * c - r * q;
        float at_ = (s - .5) * side_, long_ = (torn == 5 ? 2.1 : 1.6) * (1. - .09 * j * j);
        vec3 p = chest + f * .45 + go * at_ * long_ + down * (j * .21 + .28 * at_ * at_ + .05 * j * at_);
        float drawn_ = smoothstep(s - .15, s, age / .07), goes = 1. - smoothstep(.16 + .14 * s, .34 + .26 * s, age), away_ = length(eye - p);
        vec3 w = p + down * at.y * (core_ ? .048 : .085) * max(1., away_ * .12) * pow(sin(3.14159265 * s), .75);
        gl_Position = to_screen(a, w);
        o_normal = f; o_eye = eye - w; o_uv = vec2(at.y, core_ ? 1. : 0.);
        o_whole = vec4(1. + .8 * fire, core_ ? 1. : 0., 7. * h, core_ ? .33 : .25);
        o_piece = vec4(drawn_ * goes * (core_ ? 2. : .9) * bright * smoothstep(.4, 1., away_), t, s * 1.6 + j * .37, 0);
        return;
    }
    if (at.z > .5) {  // a ribbon: 0 and 1 the wave of the burst, 2 to 7 the light behind the two swarms of each ring, the rest sparks that fly out of it
        float s = at.x, there, much, violet = 1., thick;
        vec3 p, along;
        if (id < 7.5 && id > 1.5) {
            int k = (int(id) - 2) % 3;
            float way = k == 1 ? -1. : 1., angle = way * (3.4 * t - 2.2 * s + 3.14159265 * step(4.5, id));
            p = chest + ring(k, angle, .72 + .05 * sin(5. * t)) * (1. + .9 * gone * gone) - vec3(0, .1, 0); along = (ring(k, angle - .05, .72) - ring(k, angle + .05, .72)) * way;  // the way that s goes, or its back is to the eye
            there = smoothstep(.55, 1.1, age) * stays * pow(1. - s, 1.6) * smoothstep(0., .04, s); much = 2.3; thick = .022 * (1. - .7 * s); violet = k == 1 ? 1. : 0.;
        } else if (id < 1.5) {
            float angle = 6.2831853 * s, wide = (id < .5 ? 1.45 : 1.05) * (1. - exp(-6.5 * age));
            vec3 u = id < .5 ? vec3(1, 0, 0) : normalize(cross(vec3(0, 1, 0), eye - chest)), v = id < .5 ? vec3(0, 0, 1) : normalize(cross(eye - chest, u));
            p = chest + (u * cos(angle) + v * sin(angle)) * wide * (1. + .03 * sin(9. * angle + 7. * g)); along = v * cos(angle) - u * sin(angle);
            there = smoothstep(0., .03, age) * (1. - smoothstep(.15, .6, age)); much = 2.; thick = .06 * (1. - .6 * smoothstep(0., .45, age)); violet = id < .5 ? 1. : 0.;
        } else {
            vec3 out_ = normalize(vec3(h, .25 + .75 * g, e) - .5 + 1e-4);
            float far_ = (.6 + .9 * d) * (1. - exp(-8. * age)), tail = far_ * (1. - exp(-8. * max(0., age - .07)) * .85 - .15 * exp(-3. * age));
            p = chest + out_ * mix(far_, min(tail, far_), s) - vec3(0, 1.2 * age * age, 0); along = -out_;
            there = smoothstep(0., .03, age) * (1. - smoothstep(.2, .65, age)) * (1. - s); much = 2.2; thick = .02; violet = fract(id * .5) < .25 ? 1. : 0.;
        }
        vec3 look_ = eye - p;
        float away = length(look_);
        vec3 w = p + normalize(cross(along, look_) + 1e-6) * at.y * max(thick, .0022 * away);
        gl_Position = to_screen(a, w);
        o_normal = look_ / max(away, .001); o_eye = eye - w; o_uv = vec2(at.y, 0);
        o_whole = vec4(much, violet, 31. * h, .25);
        o_piece = vec4(there * smoothstep(.4, 1., away) * bright, t, 0, 0);
        return;
    }
    bool core = id < 2., blast = !core && id < 16., head = !core && !blast && id < 22.;  // the fire in the middle, the smoke of the burst, a light in each swarm, and the Void that stays
    vec3 out_ = normalize(vec3(h, g, e) - .5 + 1e-4), f = normalize(eye - chest), p;
    float wide, there, much = .5;
    if (core) { p = chest + f * .25; wide = (.2 + .65 * (1. - exp(-9. * age))) * (id < .5 ? 1. : .6); there = smoothstep(0., .03, age) * (1. - smoothstep(.08, .4, age)); much = 1.5; }
    else if (blast) { p = chest + out_ * (.15 + .65 * (1. - exp(-5. * age)) * (.5 + .5 * d)) + vec3(0, .25 * age, 0); wide = .16 + .34 * (1. - exp(-4. * age)); there = smoothstep(0., .05, age) * (1. - smoothstep(.25, 1.1, age)); much = 1.2; if (torn > 0) { wide *= .6; much = .5; } }
    else if (head) {
        int k = (int(id) - 16) % 3;
        p = chest + ring(k, (k == 1 ? -1. : 1.) * (3.4 * t + 3.14159265 * step(18.5, id) - .12), .72 + .05 * sin(5. * t)) * (1. + .9 * gone * gone) - vec3(0, .1, 0);
        wide = .15 + .03 * sin(13. * t + id); there = smoothstep(.55, 1.1, age) * stays; much = .9;
    } else { float turn = 6.2831853 * g + .9 * t; p = chest + vec3(cos(turn) * .4, 1.5 * fract(h + .18 * t) - .95, sin(turn) * .4); wide = .18 + .12 * e; there = smoothstep(.5, 1.2, age) * stays * sin(3.14159265 * fract(h + .18 * t)) * .9; }
    vec3 r = normalize(cross(vec3(0, 1, 0), f)), top = cross(f, r);
    float turned = 6.2831853 * g + (e - .5) * 2. * t;
    vec2 c = mat2(cos(turned), sin(turned), -sin(turned), cos(turned)) * at.xy * wide;
    vec3 w = p + r * c.x + top * c.y;
    gl_Position = to_screen(a, w);
    o_normal = f; o_eye = eye - w; o_uv = at.xy;
    o_whole = vec4(much, core && id > .5 || head && (int(id) - 16) % 3 != 1 ? 0. : 1., 31. * h, core || head ? 0. : 1.);
    o_piece = vec4(there * smoothstep(.5, 1.6, length(eye - p)) * bright, t, 0, 0);
}
// ---- the blow of his right arm in his Super: nanites leave the arm and are a claw on it, which goes to pieces after the blow (all Ours) ----
// bone.x: 0 and 1 the claw, with the light in its talons and, in 1, what its points leave in the air; 2 the same from the other side, and what flies off.
// Row 240.w: which blow; 241.x: seconds since it began, .y: when it lands; 242.w: how long the claw is; 246: his hand, 247: the way that his arm points, 248: across it, 249: across the way that it swings.
// Row 8 on: his hand and that way in the last moments, the last one first (blow_waits in own_body.c).
void was(int a, float s, out vec3 hand, out vec3 way) {
    float x = clamp(s, 0., 1.) * 23.;
    int n = min(int(x), 22);
    hand = mix(rows[a + 8 + 2 * n].xyz, rows[a + 10 + 2 * n].xyz, x - float(n));
    way = normalize(mix(rows[a + 9 + 2 * n].xyz, rows[a + 11 + 2 * n].xyz, x - float(n)) + 1e-5);
}
vec3 talon(vec3 from, vec3 z, vec3 x, vec3 y, float j, float s, float wide, float long_) {  // j: -2 to 2; s: 0 at the hand, 1 the point
    float middle_ = 1. - .07 * j * j;
    return from + z * (.02 + long_ * middle_ * s * (1. - .10 * s * s)) + x * j * (.034 + wide * sin(2.0 * s)) + y * (.10 * long_ * sin(3.14159265 * s) - .30 * long_ * s * s * s);
}
void blows(int a) {
    const vec3 tip[4] = vec3[4](vec3(0, 0, 1.25), vec3(.5, 0, -.6), vec3(-.3, .42, -.6), vec3(-.3, -.42, -.6));
    const int side[12] = int[12](0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2);
    int part = int(bone.x), which = int(rows[a + 240].w + .5);
    float t = rows[a + 240].x, age = rows[a + 241].x, lands = rows[a + 241].y, bright = rows[a + 241].w, id = uv.x, key = id + 1733. * float(part) + 91001.;
    float h = chance(key + 1.), g = chance(key + 9001.), d = chance(key + 17003.), e = chance(key + 26007.);
    vec3 eye = rows[a + 7].xyz, hand = rows[a + 246].xyz, z = rows[a + 247].xyz, n_way = length(rows[a + 249].xyz) > 1e-5 ? normalize(rows[a + 249].xyz) : rows[a + 248].xyz, x = normalize(n_way - z * dot(n_way, z) + 1e-5), y = cross(z, x);
    float grows = smoothstep(0., .75 * lands, age), out_ = smoothstep(lands - .12, lands - .03, age), gone = smoothstep(lands + .17, lands + .42, age), fire = exp(-9. * abs(age - lands));
    float long_ = rows[a + 242].w * (.22 + .78 * out_) * grows * (which == 5 ? 1.2 : 1.), wide = .20 * (.5 + .5 * out_);
    gl_Position = vec4(0, 0, -1, 1);  // not there
    o_uv = vec2(0); o_normal = vec3(0, 0, 1); o_eye = vec3(0);
    if ((picture & 262144u) == 0u) {
        float j = floor(h * 5.) - 2., s, come = smoothstep(.5 * d, .5 * d + .5, grows);
        vec3 p, along, off;
        float turn = 6.2831853 * g + (e - .5) * 5. * t;
        if (d < .92) {  // a talon
            s = pow(fract(e * 7. + .5 * t * (.4 + g)), .8);
            p = talon(hand, z, x, y, j, s, wide, long_); along = normalize(talon(hand, z, x, y, j, s + .02, wide, long_) - p + z * 1e-4);
            off = (x * cos(turn) + y * sin(turn)) * (.050 * pow(max(1. - s, 0.), .75) + .001);
        } else if (d < .985) {  // around his hand and up the arm
            s = fract(g * 13. + .35 * t); along = z;
            p = hand + z * (.16 - .46 * s); off = (x * cos(turn) + y * sin(turn)) * (.075 + .045 * sin(3.14159265 * s) + .02 * e);
        } else {  // loose
            s = fract(g * 17. + .8 * t); along = normalize(z + .8 * (x * cos(turn) + y * sin(turn)));
            p = hand + z * s * long_; off = (x * cos(turn) + y * sin(turn)) * (.12 + .22 * e);
        }
        vec3 begin_ = hand - z * (.05 + .25 * h) + off * .4;
        p = mix(begin_, p + off, come);
        vec3 blown = normalize(vec3(h, g, e) - .5 + 1e-4);
        p += (z * (.1 + .4 * g) + blown * (.2 + .4 * d)) * gone * (1.4 - .4 * gone) - vec3(0, .35 * gone * gone, 0);
        along = normalize(along + blown * 1.5 * gone - off * (d < .84 ? 1. : -2.));
        vec3 u = normalize(cross(vec3(0, 1, 0), along) + 1e-5), v = cross(along, u);
        float spin = 40. * h + (2. + 5. * e) * t * (d < .84 ? .2 : 1.);
        u = u * cos(spin) + v * sin(spin); v = cross(along, u);
        float size = rows[a + 241].z * (.75 + 1.0 * g * g) * come * (1. - gone) * (d < .84 ? 1.3 - .9 * s : .8);
        int corner = int(uv.y), k = corner % 3, n = corner / 3 * 3;
        vec3 q = tip[side[corner]] * vec3(.6, .45, 1.7) * size, n_ = cross(tip[side[n + 1]] - tip[side[n]], tip[side[n + 2]] - tip[side[n]]);
        vec3 w = p + u * q.x + v * q.y + along * q.z;
        gl_Position = to_screen(a, w);
        o_normal = normalize(u * n_.x + v * n_.y + along * n_.z);
        o_eye = eye - w;
        float wave = pow(.5 + .5 * sin(13. * s - 16. * t + j), 5.);
        o_uv = vec2(clamp((e > .8 ? .8 : .06) + .7 * wave + .5 * fire + .5 * gone, 0., 1.4) * bright, chance(key + 33013.) < .45 ? 1. : 0.);
        o_whole = vec4(k == 0, k == 1, k == 2, e);
        return;
    }
    if (at.z > .5) {
        float s = at.x, there, warm, sheet, across = at.y, far_;
        vec3 p, along;
        if (part == 0 || id > 11.5) {  // the light in the talons: a core and a wider sheet of the Void around it
            if (id > 9.5) return;
            float j = mod(id, 5.) - 2.;
            p = talon(hand, z, x, y, j, s, wide, long_); along = normalize(p - talon(hand, z, x, y, j, s + .02, wide, long_) + 1e-6);
            sheet = step(4.5, id);
            there = smoothstep(.2, .7, grows) * (.25 + .75 * out_) * (1. - gone) * smoothstep(0., .08, s) * smoothstep(0., .15, 1. - s); warm = .7 + .9 * fire;
            vec3 look_ = eye - p;
            vec3 w = p + normalize(cross(along, look_) + 1e-6) * across * (sheet > .5 ? .06 : .024) * (1. - .9 * s);
            far_ = length(look_);
            gl_Position = to_screen(a, w);
            o_normal = look_ / max(far_, .001); o_eye = eye - w;
            o_piece = vec4(there * bright * (sheet > .5 ? .55 : 1.2), t, s * long_, 0);
        } else {  // what the claw tears into the air: behind the point of each talon a scratch, thin at both ends, a core and its light; it stays a moment and goes from its old end on
            if (part != 1 || id > 9.5) return;
            float j = mod(id, 5.) - 2., full = rows[a + 242].w * (which == 5 ? 1.2 : 1.), after = age - lands;
            vec3 from, way, next, then_;
            was(a, s, from, way); was(a, s + .02, next, then_);
            p = talon(from, way, n_way, normalize(cross(way, n_way) + 1e-5), j, .97, .20, full);
            along = normalize(p - talon(next, then_, n_way, normalize(cross(then_, n_way) + 1e-5), j, .97, .20, full) + 1e-6);
            sheet = step(4.5, id);
            // and flies on ahead (after a spin: away from him to all sides) and grows, as far as the blow reaches. The next blow is there .2 seconds after this one has landed
            float lasts = which == 5 ? .40 : .20, flown = clamp(after / lasts, 0., 1.);
            vec3 ahead_ = normalize(vec3(rows[a + 4].z, 0, rows[a + 6].z) + 1e-5), flat_ = normalize(vec3(way.x, 0, way.z) + ahead_ * .001);
            flown = 1. - (1. - flown) * (1. - flown);
            p += (which == 4 ? flat_ : normalize(ahead_ + .35 * flat_)) * rows[a + 247].w * flown * (which == 5 ? 1.3 : 1.) + n_way * j * .30 * flown;
            there = smoothstep(-.06, -.01, after) * (1. - smoothstep(.55 * lasts, lasts, after + .06 * (s - .5))) * (1. - .12 * j * j);
            warm = .8 + .9 * fire;
            vec3 look_ = eye - p;
            far_ = length(look_);
            vec3 w = p + normalize(cross(along, look_) + 1e-6) * across * (sheet > .5 ? .17 : .075) * (1. + 1.2 * flown) * pow(sin(3.14159265 * clamp(s, .0, 1.)), .8) * (1. - .1 * j * j);
            gl_Position = to_screen(a, w);
            o_normal = look_ / max(far_, .001); o_eye = eye - w;
            o_piece = vec4(there * bright * (sheet > .5 ? .7 : 2.2), t, s * 1.6 + j * .37, 0);
        }
        o_piece.x *= smoothstep(.3, .9, far_);
        o_uv = vec2(across, sheet > .5 ? 0. : 1.);
        o_whole = vec4(warm, 1., 7. * h + float(part), sheet > .5 ? .4 : .33);
        return;
    }
    bool pictures = rows[a + 240].z >= 0., core = part == 0 && id < 3.;
    vec3 from, way, p;
    float s = fract(h + 1.1 * t * (.5 + g)), there, size;
    was(a, part == 0 ? 0. : .8 * s, from, way);
    if (core) { p = hand + z * (.1 + .25 * id * long_); there = grows * (1. - gone) * (.6 + .8 * fire); size = .22 + .12 * fire; }
    else {
        p = from + way * (.1 + (long_ + .1) * (part == 0 ? g : .35 + .65 * g)) + (vec3(h, e, d) - .5) * (.12 + .25 * s) + vec3(0, .2 * s, 0) + z * gone * .7 * g;
        there = sin(3.14159265 * s) * grows * (.12 + .25 * out_) * (1. - smoothstep(lands + .08, lands + .28, age)); size = .07 + .12 * e + .08 * out_;
    }
    vec3 f = normalize(eye - p), r = normalize(cross(vec3(0, 1, 0), f)), top = cross(f, r);
    float turned = 6.2831853 * g + (e - .5) * 3. * t;
    vec3 w = p + r * dot(vec2(cos(turned), -sin(turned)), at.xy) * size + top * dot(vec2(sin(turned), cos(turned)), at.xy) * size;
    gl_Position = to_screen(a, w);
    o_normal = f; o_eye = eye - w; o_uv = at.xy;
    o_whole = vec4(core ? .7 : .5, core && id < .5 ? 0. : 1., core || !pictures ? 31. * h : floor(4. * h), core ? 0. : pictures ? 2. : 1.);
    o_piece = vec4(there * smoothstep(.5, 1.4, length(eye - p)) * bright, t, 0, 0);
}
void threads(int a) {
    const vec3 tip[4] = vec3[4](vec3(0, 0, 1.25), vec3(.5, 0, -.6), vec3(-.3, .42, -.6), vec3(-.3, -.42, -.6));
    const int side[12] = int[12](0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2);
    int who = int(bone.x);
    bool left = bone.y == 0u, air = (picture & 262144u) != 0u;
    vec4 end = rows[a + 246 + who];
    gl_Position = vec4(0, 0, -1, 1);  // not there
    o_uv = vec2(0); o_normal = vec3(0, 0, 1); o_eye = vec3(0);
    if (end.w < .5) return;
    float t = rows[a + 240].x, age = rows[a + 249][who], gone = rows[a + 250][who], id = uv.x, key = id + 977. * float(who) + 4001. * float(bone.y);
    float h = chance(key + 1.), g = chance(key + 9001.), d = chance(key + 17003.), e = chance(key + 26007.);
    vec3 eye = rows[a + 7].xyz;
    g_from = to_world(a, of_bone(a, left ? 27 : 25, vec3(left ? -.405 : .405, 1.131, -.336)));  // the palm
    g_to = end.xyz;
    vec3 way = g_to - g_from, body_side = normalize(to_world(a, vec3(left ? -1 : 1, 0, 0)) - to_world(a, vec3(0)));
    g_long = max(length(way), .01);
    g_side = normalize(cross(vec3(0, 1, 0), way) + vec3(1e-5)); g_up = normalize(cross(way, g_side));
    g_over = mix(g_from, g_to, .42) + body_side * g_long * (.10 + .02 * sin(1.3 * t + float(who))) + vec3(0, g_long * (.045 + .02 * sin(1.7 * t + 2. * float(who))), 0);
    // It shoots out of the hand, and in the end comes loose from the other one and is drawn in
    float reach = smoothstep(0., .22, age), stays = 1. - gone * gone * (3. - 2. * gone), upto = reach * stays, burst = exp(-7. * age) + sin(3.14159265 * gone);
    if (!air) {
        bool around = d > .78 && gone <= 0.;  // some fly around whoever is at the end
        float s = fract(h - t * (.28 + .30 * g)), there = smoothstep(0., .06, s) * (1. - smoothstep(upto - .05, upto, s));
        vec3 p = strand(s, floor(7. * e), t), next = strand(s - .01, floor(7. * e), t);
        vec3 off = normalize(vec3(g - .5, e - .5, h - .5) + 1e-4) * (.008 + .05 * d * d) * sin(3.14159265 * s);
        if (around) {
            float turn = 6.2831853 * h + (e < .5 ? 1. : -1.) * (2.5 + 3. * g) * t, high = .75 * sin(1.7 * t * (.5 + g) + 31. * e), wide = .42 + .16 * sin(3. * t + 17. * g);
            p = g_to + vec3(cos(turn) * wide, high, sin(turn) * wide); next = p + vec3(-sin(turn), .2, cos(turn)) * (e < .5 ? .05 : -.05);
            off = vec3(0); s = 1.; there = smoothstep(.2, .5, age);
        }
        p += off;
        vec3 z = normalize(next - p + off * .2 + 1e-5), x = normalize(cross(vec3(0, 1, 0), z) + 1e-5), y = cross(z, x);
        float spin = (3. + 6. * e) * t + 40. * h;
        x = x * cos(spin) + y * sin(spin); y = cross(z, x);
        float wave = pow(.5 + .5 * sin(11. * s + 9. * t + 2. * float(who)), 5.);
        float size = rows[a + 241].z * (.28 + .55 * e * e) * there * (.4 + .6 * smoothstep(0., .2, s)) * smoothstep(.2, .7, length(eye - p));
        int corner = int(uv.y), k = corner % 3, n = corner / 3 * 3;
        vec3 q = tip[side[corner]] * vec3(.5, .4, 1.5) * size, n_ = cross(tip[side[n + 1]] - tip[side[n]], tip[side[n + 2]] - tip[side[n]]);
        vec3 w = p + x * q.x + y * q.y + z * q.z;
        gl_Position = to_screen(a, w);
        o_normal = normalize(x * n_.x + y * n_.y + z * n_.z);
        o_eye = eye - w;
        o_uv = vec2(clamp((e > .88 ? .8 : .05) + .8 * wave + .4 * burst, 0., 1.4) * rows[a + 241].w, chance(key + 33013.) < max(rows[a + 243].w, .8) ? 1. : 0.);  // most are of the Void here, with a few embers
        o_whole = vec4(k == 0, k == 1, k == 2, e);
        return;
    }
    bool pictures = rows[a + 240].z >= 0.;  // of the Void (void.pic)
    if (at.z > .5) {  // a ribbon: 0 the core, 1 to 4 thin ones, and the rest wide sheets of the Void around them. All of them are the_void in own_body.frag
        bool sheet = id > 4.5;
        float s = at.x * upto, pulse = pow(.5 + .5 * sin(10. * s + 8.5 * t + 2.1 * id), 7.);
        vec3 p = sheet ? mix(middle_of(s), strand(s, id, t), .7) : id < .5 ? mix(middle_of(s), strand(s, id, t), .35) : strand(s, id, t);
        vec3 q = s > .5 ? strand(s - .01, id, t) : strand(s + .01, id, t), along = normalize((q - strand(s, id, t)) * (s > .5 ? -1. : 1.) + 1e-6), look_ = eye - p;
        float away = length(look_), wide = sheet ? (.022 + .03 * g) * (.3 + .7 * smoothstep(0., .25, s)) * (1. + .35 * pulse) : max((id < .5 ? .013 : .005 + .006 * g) * (1. + .8 * pulse), .0021 * away);
        vec3 w = p + normalize(cross(along, look_) + 1e-6) * at.y * wide;
        gl_Position = to_screen(a, w);
        o_normal = look_ / max(away, .001); o_eye = eye - w;
        o_uv = vec2(at.y, id < .5 ? 1. : 0.);
        o_whole = vec4(.65 + .8 * pulse + .6 * burst, 1., 7. * h, sheet ? .4 : .33);
        o_piece = vec4(smoothstep(0., .05, s) * smoothstep(0., sheet ? .1 : .04, 1. - at.x) * smoothstep(.15, .5, away) * rows[a + 241].w, t, s * g_long, 0);
        return;
    }
    bool palm = id < 2., end_ = !palm && id < 12., smoke = end_ ? id > 4. : d > .5, flame = smoke && pictures;  // a light in the hand and on whoever is there; the rest goes along
    float s = palm ? 0. : end_ ? 1. : fract(h - t * (.16 + .2 * g)), there = palm ? smoothstep(0., .1, age) * (1. - gone * gone) : end_ ? smoothstep(.15, .3, age) * (1. - smoothstep(0., .3, gone)) : sin(3.14159265 * s) * (1. - smoothstep(upto - .08, upto, s));
    vec3 p = palm ? g_from : end_ ? g_to + (vec3(h, g, e) - .5) * vec3(.5, 1., .5) : strand(s, floor(7. * e), t) * .5 + middle_of(s) * .5;
    vec3 f = normalize(eye - p), r = normalize(cross(vec3(0, 1, 0), f)), top = cross(f, r);
    float turned = 6.2831853 * g + (e - .5) * 2.4 * t, wide = palm ? .035 + .02 * burst + .004 * sin(17. * t) : end_ ? (smoke ? .42 : .16) : smoke ? .07 + .11 * e : .02 + .03 * e;
    if (flame) {  // they come off the thread, and rise from whoever is at its end
        float life = fract(h * 7. + t * (.5 + .4 * g));
        wide = min((end_ ? .12 : .035 + .045 * e) * (.6 + .6 * life), .016 * length(eye - p));  // small before the eye: in first person they begin there
        p += end_ ? vec3(0, .7 * life - .2, 0) : (g_side * cos(6.2831853 * g) + g_up * sin(6.2831853 * g)) * (.03 + .14 * life) + vec3(0, .06 * life, 0);
        there *= sin(3.14159265 * life) * (end_ ? 1. : smoothstep(1., 2.5, length(eye - p)));
    }
    vec2 c = mat2(cos(turned), sin(turned), -sin(turned), cos(turned)) * at.xy * wide;
    vec3 w = p + r * c.x + top * c.y;
    gl_Position = to_screen(a, w);
    o_normal = f; o_eye = eye - w; o_uv = at.xy;
    o_whole = vec4(palm ? .3 + .35 * burst : smoke ? .5 : .35, 1., flame ? floor(4. * h) : 31. * h, flame ? 2. : smoke ? 1. : 0.);
    o_piece = vec4(there * (palm ? 1. : smoothstep(.5, 1.6, length(eye - p))) * rows[a + 241].w, t, 0, 0);
}

// ---- nanites that fly from his gauntlet to whom he hit, and on to the next one (all Ours) ----
// bone.x: which one. Row 240: the time; 241 to 243 as for the swarm. Of each three rows from 8 on: where it begins and how many seconds it takes; where it ends
// and whether it is there; how old it is and its number (darts_wait in own_body.c). The head flies in a bow, its trail of the Void comes after it and fades.
vec3 trail(float s, float k, float t) {
    float r = (.018 + .05 * chance(k + 7.)) * pow(max(0., sin(3.14159265 * clamp(s, 0., 1.))), .5), angle = k * 2.3999632 + 8. * s * (mod(k, 2.) < .5 ? 1. : -1.) + 3. * t;
    return middle_of(s) + (g_side * cos(angle) + g_up * sin(angle)) * r;
}
void darts(int a) {
    const vec3 tip[4] = vec3[4](vec3(0, 0, 1.25), vec3(.5, 0, -.6), vec3(-.3, .42, -.6), vec3(-.3, -.42, -.6));
    const int side[12] = int[12](0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2);
    int r_ = a + 8 + 3 * int(bone.x);
    vec4 from = rows[r_], to = rows[r_ + 1];
    gl_Position = vec4(0, 0, -1, 1);  // not there
    o_uv = vec2(0); o_normal = vec3(0, 0, 1); o_eye = vec3(0);
    if (to.w < .5) return;
    float t = rows[a + 240].x, takes = from.w, age = rows[r_ + 2].x, which = rows[r_ + 2].y, id = uv.x, key = id + 613. * which, bright = rows[a + 241].w;
    float h = chance(key + 1.), g = chance(key + 9001.), d = chance(key + 17003.), e = chance(key + 26007.);
    vec3 eye = rows[a + 7].xyz;
    g_from = from.xyz; g_to = to.xyz;
    vec3 way = g_to - g_from;
    g_long = max(length(way), .01);
    g_side = normalize(cross(vec3(0, 1, 0), way) + vec3(1e-5)); g_up = normalize(cross(way, g_side));
    float bow = 3.14159265 * (chance(which + 3.) * 1.2 - .1);  // to either side or over the line, never into the ground
    g_over = mix(g_from, g_to, .45) + (g_side * cos(bow) + g_up * sin(bow)) * min(g_long * .11, 1.2);
    float u = clamp(age / takes, 0., 1.), head = u * (.55 + .45 * u), after = max(0., age - takes), last = min(head, pow(clamp((age - .35 * takes) / (.65 * takes + .55), 0., 1.), 1.4));
    float fades = 1. - smoothstep(.2, .62, after), hit = step(takes, age), burst = hit * exp(-9. * after);
    vec3 out_ = normalize(vec3(h, g, e) - .5 + 1e-4);
    if ((picture & 262144u) == 0u) {  // most are the head, the rest stay behind and go out
        bool first = d < .62;
        float s = first ? max(0., head - h * h * min(.3, 1.3 / g_long)) : mix(last, head, h);
        vec3 off = first ? (g_side * cos(6.2831853 * g + 14. * t) + g_up * sin(6.2831853 * g + 14. * t)) * (.03 + .10 * e) * smoothstep(0., .12, age) : out_ * (.03 + .12 * g);
        vec3 p = trail(s, floor(5. * e), t) + off, z = normalize(way);
        float there = first ? smoothstep(0., .04, age) : .6 * step(h, .999) * smoothstep(0., .1, head);
        if (first && hit > .5) { p += out_ * (.15 + .6 * g) * (1. - exp(-8. * after)) - vec3(0, 1.1 * after * after, 0); z = out_; }
        vec3 x = normalize(cross(vec3(0, 1, 0), z) + 1e-5), y = cross(z, x);
        float spin = (5. + 9. * e) * t + 40. * h;
        x = x * cos(spin) + y * sin(spin); y = cross(z, x);
        float size = max(rows[a + 241].z * (.65 + .9 * g * g), .0028 * length(eye - p)) * there * fades * smoothstep(.2, .7, length(eye - p));
        int corner = int(uv.y), k = corner % 3, n = corner / 3 * 3;
        vec3 q = tip[side[corner]] * vec3(.5, .4, 1.9) * size, n_ = cross(tip[side[n + 1]] - tip[side[n]], tip[side[n + 2]] - tip[side[n]]);
        vec3 w = p + x * q.x + y * q.y + z * q.z;
        gl_Position = to_screen(a, w);
        o_normal = normalize(x * n_.x + y * n_.y + z * n_.z);
        o_eye = eye - w;
        o_uv = vec2(clamp((e > .8 ? .9 : .2) + .5 * float(first) + .6 * burst, 0., 1.4) * bright, chance(key + 33013.) < max(rows[a + 243].w, .8) ? 1. : 0.);
        o_whole = vec4(k == 0, k == 1, k == 2, e);
        return;
    }
    bool pictures = rows[a + 240].z >= 0.;  // of the Void (void.pic)
    if (at.z > .5) {  // a ribbon: 0 the core, 1 and 2 thin ones, 3 and 4 sheets of the Void, 5 the small wave where it ends
        if (id > 4.5) {
            if (hit < .5) return;
            float angle = 6.2831853 * at.x, wide = .6 * (1. - exp(-9. * after));
            vec3 f = normalize(eye - g_to), r = normalize(cross(vec3(0, 1, 0), f)), v = cross(f, r), along = v * cos(angle) - r * sin(angle), p = g_to + f * .3 + (r * cos(angle) + v * sin(angle)) * wide;
            vec3 w = p + normalize(cross(along, eye - p) + 1e-6) * at.y * max(.04 * (1. - .7 * smoothstep(0., .3, after)), .002 * length(eye - p));
            gl_Position = to_screen(a, w);
            o_normal = f; o_eye = eye - w; o_uv = vec2(at.y, 0);
            o_whole = vec4(1.6, 1., 7. * h, .25);
            o_piece = vec4((1. - smoothstep(.08, .34, after)) * smoothstep(.4, 1., length(eye - p)) * bright, t, 0, 0);
            return;
        }
        bool sheet = id > 2.5;
        float s = mix(last, head, at.x), step_ = at.x > .5 ? -.01 : .01;
        vec3 p = id < .5 ? mix(middle_of(s), trail(s, id, t), .3) : trail(s, id, t), along = normalize((trail(s + step_, id, t) - trail(s, id, t)) * sign(step_) + 1e-6), look_ = eye - p;
        float away = length(look_), wide = (sheet ? .05 + .05 * g : max(id < .5 ? .028 : .011, .0022 * away)) * (.25 + .75 * at.x);
        wide = min(wide, .011 * away);  // thin before the eye: in first person they begin there
        vec3 w = p + normalize(cross(along, look_) + 1e-6) * at.y * wide;
        gl_Position = to_screen(a, w);
        o_normal = look_ / max(away, .001); o_eye = eye - w;
        o_uv = vec2(at.y, id < .5 ? 1. : 0.);
        o_whole = vec4(.9 + .8 * at.x * at.x * (1. - hit), 1., 7. * h, sheet ? .4 : .33);
        o_piece = vec4(pow(at.x, .8) * smoothstep(0., .04, 1. - at.x) * step(.002, head - last) * fades * smoothstep(.15, .5, away) * bright, t, s * g_long, 0);
        return;
    }
    bool light_ = id < 2., palm = !light_ && id < 3., end_ = !light_ && !palm && id < 10., flame = pictures && !light_ && !palm && (end_ ? id > 4. : true);  // the head, a light on the gauntlet, what is where it ends, and flames along its way
    float s = mix(last, head, h), life = fract(h * 7. + 1.6 * t), wide, there;
    vec3 p;
    if (light_) { p = middle_of(head); wide = (id < .5 ? .25 : .11) + .04 * sin(31. * t + id); there = smoothstep(0., .03, age) * (1. - smoothstep(0., .12, after)); }
    else if (palm) { p = g_from; wide = .09 * (1. + 4. * age); there = 1. - smoothstep(.03, .2, age); }
    else if (end_) { p = g_to + out_ * (.1 + .45 * (1. - exp(-7. * after))) + vec3(0, .3 * after, 0); wide = id < 3.5 ? .5 * (1. - exp(-12. * after)) : .10 + .16 * d; there = hit * (1. - smoothstep(id < 3.5 ? .05 : .15, id < 3.5 ? .25 : .48, after)); }
    else { p = trail(s, floor(5. * e), t) + out_ * .10 * life; wide = (.05 + .06 * e) * (.6 + .6 * life); there = .8 * sin(3.14159265 * life) * fades * step(.01, head - last); }
    wide = min(wide, (flame ? .014 : .05) * length(eye - p));
    vec3 f = normalize(eye - p), r = normalize(cross(vec3(0, 1, 0), f)), top = cross(f, r);
    float turned = 6.2831853 * g + (e - .5) * 3. * t;
    vec2 c = mat2(cos(turned), sin(turned), -sin(turned), cos(turned)) * at.xy * wide;
    vec3 w = p + r * c.x + top * c.y;
    gl_Position = to_screen(a, w);
    o_normal = f; o_eye = eye - w; o_uv = at.xy;
    o_whole = vec4(light_ ? 1.1 : palm ? .6 : end_ && !flame ? 1. : .6, id > .5 && id < 1.5 ? 0. : 1., flame ? floor(4. * h) : 31. * h, flame ? 2. : 0.);
    o_piece = vec4(there * smoothstep(.15, .6, length(eye - p)) * bright, t, 0, 0);
}

void main() {
    int a = gl_InstanceIndex * 256;
    float time = rows[a + 7].w - 1.;  // of the character screen; less than nothing elsewhere
    vec4 lamp = time >= 0. ? rows[a + 252] : vec4(0);
    o_picture = picture;
    o_first = a;
    o_lamp = vec4(rows[a + 7].xyz - to_world(a, lamp.xyz), lamp.w * (1. - smoothstep(7.05, 8.21, time)));
    if ((picture & 2048u) != 0u) { crystal(a, lamp, time); return; }
    o_whole = o_piece = vec4(0);
    if ((picture & 1048576u) != 0u) { if (rows[a + 240].y > 2.5) darts(a); else if (rows[a + 240].y > 1.5) blows(a); else if (rows[a + 240].y > .5) marks(a); else threads(a); return; }
    if ((picture & 524288u) != 0u) { on_him(a); return; }
    if ((picture & 393216u) != 0u) { nanite(a); return; }
    vec4 x = vec4(0), y = x, z = x;
    float collar = 0.;
    for (int i = 0; i < 4; i++) {
        int b = a + 8 + int(bone[i]) * 3;
        x += rows[b] * weight[i]; y += rows[b + 1] * weight[i]; z += rows[b + 2] * weight[i];
        if (bone[i] == 42u || bone[i] == 59u || bone[i] == 63u) collar += weight[i];
    }
    vec3 moved = at, turned = normal;
    if (time >= 0. && (picture & 512u) != 0u && collar > .5) feathers(moved, turned, time);
    if (rows[a + 244].x > 0.) {  // the Void that burns on him: his body once more, a little wider, but not his right arm
        float arm = 0.;
        for (int i = 0; i < 4; i++) if (weight[i] > 0.) { uint b = bone[i]; if (b == 22u || b == 21u || b == 25u || b == 55u || b == 2u || b == 23u || b == 7u || b == 51u || b == 47u || b == 9u || b == 43u || b == 1u || b == 19u || b == 50u || b == 31u || b == 15u || b == 34u || b == 54u) arm += weight[i]; }
        o_whole = vec4(1. - arm, 0, 0, 0);
        o_piece = vec4(at, rows[a + 245].x);
        moved += normal * (rows[a + 244].y > .5 ? .003 : .006 + .010 * (.5 + .5 * sin(23. * at.y - 5. * rows[a + 245].x + 9. * at.x)));
    }
    else if (rows[a + 244].z > 0.) {  // his right forearm: bracer() in own_body.frag
        for (int i = 0; i < 4; i++) if (bone[i] == 21u || bone[i] == 25u || bone[i] == 22u) o_whole.x += weight[i];
        o_piece = vec4(at, rows[a + 244].w);
    }
    vec4 p = vec4(moved, 1);
    vec3 w = to_world(a, vec3(dot(x, p), dot(y, p), dot(z, p)));
    gl_Position = to_screen(a, w);
    vec3 n = vec3(dot(x.xyz, turned), dot(y.xyz, turned), dot(z.xyz, turned));
    o_normal = vec3(dot(rows[a + 4].xyz, n), dot(rows[a + 5].xyz, n), dot(rows[a + 6].xyz, n));
    o_eye = rows[a + 7].xyz - w;
    o_uv = uv;
}

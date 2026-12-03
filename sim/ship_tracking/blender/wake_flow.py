"""Bake foam concentration, submerged bubbles and crest height in water coordinates.

Lengths use Blender scene units. The straight passage starts before frame one,
so the stern already has a wake. Each detached packet retains its emission
position and age as the hull advances. This is a visual transport model.
"""
import math
import struct
import zlib

import numpy as np


# Local waterline measured on the feeder mesh, from stem to transom.
STATIONS = np.array([
    (0.018, 0), (0.025, 0.0106), (0.05, 0.0262), (0.10, 0.044),
    (0.15, 0.058), (0.20, 0.067), (0.25, 0.0734), (0.32, 0.0775),
    (0.75, 0.0775), (0.85, 0.0743), (0.9, 0.0695), (0.95, 0.051),
    (0.975, 0.0177), (0.98, 0),
])
NX, NY = 320, 1280
COLS, ROWS = 16, 4
COUNT = COLS * ROWS
SPAN_X, SPAN_Y = 8.0, 32.0


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def bell(x, width):
    return np.exp(-np.square(x / width))


def releases(duration):
    """Generate unequal breaking events on each side, including pre-roll."""
    rng = np.random.default_rng(126)
    events = []
    for side in (-1, 1):
        birth = -14.0 + rng.uniform(0, 0.6)
        while birth < duration:
            # Clouds of overlapping, shearing lobes unravel into smaller flecks.
            spread = rng.uniform(0.65, 1.25)
            strength = rng.uniform(0.46, 1.12) * (1 if side < 0 else 0.70)
            lifetime = rng.uniform(6.8, 10.8)
            drift = rng.uniform(0.12, 0.24)
            lobes = []
            for _ in range(15):
                lobes.append((rng.normal(0, 0.112), rng.normal(0, 0.18),
                              rng.uniform(0.023, 0.104), rng.uniform(0.4, 1.0)))
            events.append((birth, side, spread, strength, lifetime, drift, lobes))
            birth += rng.uniform(0.78, 2.55)
    return events


def water_field(t, length, speed, x, y, events):
    # Origin is the initial centre of the hull. x and y are fixed in the sea.
    bow = (0.5 - STATIONS[0, 0]) * length
    d = bow + speed * t - y
    half = np.interp(d / length + STATIONS[0, 0], *STATIONS.T) * length
    across = np.abs(x) - half
    across = np.where(d < 0, np.hypot(x, d), across)
    # Incoming wave groups travel across the bow. The contact crest folds
    # around the stem, thins very quickly, and spills into a lower blue film.
    chop = (0.51 * np.sin(5.3*y + 2.8*x - 0.74*t)
            + 0.32 * np.sin(9.1*x - 3.2*y + 0.46*t)
            + 0.17 * np.sin(18*y + 6.7*x + 1.2*t))
    surge = 0.5 + 0.5 * np.sin(2.8*y - 1.2*x - 1.0*t + chop)
    contact = across - 0.034 * chop
    stem = bell(contact - 0.047, 0.134 + 0.049 * surge) * bell(np.maximum(d, 0), 0.63 + 0.38*surge)
    inner = smooth((d - 0.48) / 1.50) * smooth((11.9 - d) / 4.8)
    film = inner * bell(contact - 0.025, 0.17 + 0.23*surge) * (0.61 + 0.39*surge)
    curl = inner * bell(contact - 0.08 - 0.08*surge, 0.065 + 0.035*surge)
    curl *= smooth((chop + 0.16) / 0.88)
    foam = 1.24*stem + 0.245*film + 0.56*curl
    mist = 1.02*film + 0.66*stem
    height = 0.78*stem + 0.24*curl
    # Low, narrow ridge connecting the stem and the first breaking packets.
    ribbon = bell(contact - 0.09 - 0.24*d, 0.105 + 0.035*np.maximum(d, 0))
    ribbon *= smooth(d/0.5) * smooth((3.3-d)/2.45)
    mist += 0.36*ribbon
    foam += 0.38*ribbon*smooth((chop+0.4)/1.1)
    height += 0.29*ribbon

    for birth, side, spread, strength, life, drift, lobes in events:
        age = t - birth
        if not 0 < age < life:
            continue
        # The water slips past the hull. Only a short forward impulse remains
        # after release. Lateral velocity decays and the packet fans out.
        cy = bow + speed*birth - 0.40 + 0.14*(1-math.exp(-age/0.9))
        aft = bow + speed*t - cy
        beam = length*np.interp(aft/length + STATIONS[0, 0], *STATIONS.T)
        gap = 0.035 + drift*4.7*(1-math.exp(-age/4.7)) + 0.073*age
        cx = side*(beam + gap)
        amplitude = strength*smooth(age/0.85)*smooth((life-age)/(0.65*life))
        scale = spread*(0.50+0.145*age)
        ix = slice(*np.searchsorted(x.ravel(), [cx-1.25, cx+1.25]))
        iy = slice(*np.searchsorted(y.ravel(), [cy-1.35, cy+1.35]))
        xx, yy = x[:, ix]-cx, y[iy]-cy
        eddy = chop[iy, ix]
        u = side*xx + 0.080*eddy + 0.045*np.sin(17*yy+age*0.93)
        v = yy + 0.55*u + 0.052*np.sin(12*xx-0.65*age)
        mass = np.zeros_like(eddy)
        angle = side*0.27*age
        ca, sa = math.cos(angle), math.sin(angle)
        for ox, oy, radius, weight in lobes:
            a = (ox*ca-oy*sa)*scale
            b = (oy*ca+ox*sa)*scale
            r = radius*scale
            mass += weight*bell(u-a, 0.92*r)*bell(v-b, 1.28*r)
        cloud = (1-np.exp(-1.7*mass))*amplitude
        foam[iy, ix] += 1.18*cloud
        mist[iy, ix] += 0.49*cloud + 0.13*amplitude*bell(u,0.31*scale)*bell(v,0.34*scale)
        height[iy, ix] += 0.37*cloud

    # The propeller leaves a slowly widening, fading stream of entrained air.
    behind = d - 0.93*length
    age = np.maximum(behind, 0)
    centre = 0.095*np.sin(1.7*y - 0.16*t) + 0.10*chop
    tail = bell(x-centre, 0.48+0.115*age)*smooth(behind/0.85)*np.exp(-age/5.7)
    foam += tail*(0.36 + 0.26*chop)
    mist += 0.57*tail
    height += 0.07*tail
    edge = smooth((SPAN_X/2-np.abs(x))/0.5)*smooth((y-y[0]-0.08)/1.55)
    return (255*np.clip(np.stack((foam*edge, mist*edge, height*edge), axis=2),0,1)).astype('uint8')


def bake(length, travel, duration):
    """Return a lossless three-channel data atlas. Each tile is one time sample."""
    x = ((np.arange(NX)+0.5)/NX-0.5)[None, :] * SPAN_X
    y = ((np.arange(NY)+0.5)/NY)[..., None] * SPAN_Y - 20
    events = releases(duration)
    data = np.empty((ROWS*NY, COLS*NX, 3), dtype=np.uint8)
    for i, t in enumerate(np.linspace(0, duration, COUNT)):
        row, col = divmod(i, COLS)
        data[row*NY:(row+1)*NY, col*NX:(col+1)*NX] = water_field(
            t, length, travel/duration, x, y, events)

    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind+payload))

    header = struct.pack('>IIBBBBB', COLS*NX, ROWS*NY, 8, 2, 0, 0, 0)
    rows = b''.join(b'\0'+line.tobytes() for line in data[::-1])
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
            + chunk(b'IDAT', zlib.compress(rows, 2)) + chunk(b'IEND', b''))

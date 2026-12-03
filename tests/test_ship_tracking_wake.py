"""Regression checks for the fixed-camera feeder passage."""

import unittest

import numpy as np

from sim.ship_tracking.blender.wake_flow import releases, water_field


class WakeTransportTest(unittest.TestCase):
    length = 12.4
    duration = 191 / 24
    speed = 4.5 / duration

    def test_detached_foam_stays_behind_and_fades(self):
        # Isolate a single packet by subtracting the contact crest and film.
        # A packet rigidly attached to the ship would advance the full distance.
        event = next(e for e in releases(self.duration) if e[0] >= 0 and e[1] == -1)
        born, _, _, _, lifetime, _, _ = event
        x = np.linspace(-4, 0, 161)[None, :]
        y = np.linspace(-20, 12, 1281)[:, None]

        def parcel(age):
            def field(events):
                return water_field(born+age, self.length, self.speed, x, y, events)[:, :, 0].astype(float)
            return np.maximum(0, field([event])-field([]))

        def centre(mass):
            self.assertGreater(mass.sum(), 0)
            return np.array([(mass*x).sum(), (mass*y).sum()])/mass.sum()

        early = centre(parcel(1.5))
        later = centre(parcel(4.5))
        self.assertGreater(abs(later[0])-abs(early[0]), 0.3)
        self.assertLess(abs(later[1]-early[1]), self.speed*3*0.25)
        self.assertEqual(parcel(lifetime+0.1).sum(), 0)

    def test_atlas_edges_do_not_bleed(self):
        x = np.linspace(-4, 4, 161)[None, :]
        y = np.linspace(-20, 12, 641)[:, None]
        for t in (0, 4, self.duration):
            field = water_field(t, self.length, self.speed, x, y, releases(self.duration))
            self.assertFalse(field[[0, -1], :, :].any())
            self.assertFalse(field[:, [0, -1], :].any())
            self.assertTrue((field.max(axis=(0, 1)) > 0).all())


if __name__ == '__main__':
    unittest.main()

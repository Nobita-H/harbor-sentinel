import math


FPS = 12
RESOLUTION = (960, 540)


def ship_routes(profile):
    if profile == 'demo':
        return ((26, -7.0, -2.5, 0), (32, 5.6, 11.0, 0))
    if profile == 'crossing':
        return ((26, -8.7, 8.7, 0), (32, 9.4, -9.4, math.pi))
    raise ValueError(f'Unknown scenario profile: {profile}')
